import io
import json
import os
import re
import difflib
import zipfile
from datetime import datetime

import numpy as np
import pandas as pd
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from rapidfuzz import fuzz, process

# =============================================================================
# CONFIGURAÇÕES PADRÃO (persistidas em dados_web/ para edição pela interface)
# =============================================================================

PASTA_DADOS = "dados_web"
ARQUIVO_ZTEC_LOCAL = os.path.join(PASTA_DADOS, "ztec_base.csv")
ARQUIVO_CONFIG_LOCAL = os.path.join(PASTA_DADOS, "config_regras.json")

COL_ZTEC_COD = "ZTEC"
COL_ZTEC_NOME = "NOME DO TÉCNICO no TOA"

COL_MATERIAL = "Material"
COL_QUANTIDADE = "Quantidade lançada"
COL_DATA = "Data de atendimento"
COL_CIDADE = "Municipío"
COL_NOME = "Nome"
COL_DESCRICAO = "Descrição"
COL_TECNICO_COD = "Técnico"

COL_COD_MATERIAL = "Cód. Material"
COL_SALDO = "Saldo"
COL_NOME_EQUIPE = "Nome da Equipe"
COL_DESC_MATERIAL = "Desc. Material"
COL_COD_COMPL = "Cód. Compl."

CONFIG_PADRAO = {
    "lims": {
        "22026189": 30,
        "22026219": 100,
        "22026223": 305,
        "22026265": 300,
        "22061736": 500,
        "22057620": 20,
    },
    "subs_tecnicos": {
        "JOAO V. SANTOS": "JOAO VITOR SANTOS PINTO",
    },
    "subs_cod": {
        "22026266": "22057620",
        "22057657": "22061736",
        "22058361": "22056369",
    },
    "grupos_equivalentes": [
        ["22064608", "22025072"],
        ["22061736", "22057657"],
        ["22058361", "22056369"],
    ],
    "materiais_mesmo_item": [
        {
            "codigo": "22026265",
            "padrao": "CABO DROP LOW F FIG0 1FO BRANCO 300M",
            "variantes": [
                "CABO DROP FO LOW F FIGO BRANCO",
            ],
        }
    ],
    "regras_palavra_chave": [
        "CABO HDMI",
        "RJ45",
    ],
    "familias_substituicao_livre": ["CONTROLE", "FONTE", "ISOLADOR"],
    "limites_status3": {
        "por_codigo": {
            "22026223": {"SSA": 35, "ALH": 35, "FSA": 0},
            "22026219": {"SSA": 18, "ALH": 18, "FSA": 0},
            "22061736": {"SSA": 78, "ALH": 78, "FSA": 150},
            "22026265": {"SSA": 48, "ALH": 48, "FSA": 48},
            "22062558": {"SSA": 1, "ALH": 1, "FSA": 1},
            "22056369": {"SSA": 16, "ALH": 16, "FSA": 16},
            "22026189": {"SSA": 4, "ALH": 4, "FSA": 4},
            "22057620": {"SSA": 2, "ALH": 2, "FSA": 2},
            "22061811": {"SSA": 2, "ALH": 2, "FSA": 2},
            "22066463": {"SSA": 1, "ALH": 1, "FSA": 1},
            "22026809": {"SSA": 1, "ALH": 1, "FSA": 1},
            "22026772": {"SSA": 1, "ALH": 1, "FSA": 1},
            "22058239": {"SSA": 1, "ALH": 1, "FSA": 1},
            "22058258": {"SSA": 2, "ALH": 2, "FSA": 2},
        },
        "alh_precon_limite": 1,
    },
}

SINONIMOS = {
    "CTRL": "CONTROLE",
    "CONTROLE": "CONTROLE",
    "FONTE": "FONTE",
    "MARCADOR": "MARCADOR",
    "FITA": "FITA",
    "CABO": "CABO",
    "CONEC_RI": "CONECTOR",
    "CONEC": "CONECTOR",
    "CONECTOR": "CONECTOR",
    "FIXADOR": "FIXADOR",
    "FIXA": "FIXADOR",
    "DIVISOR": "DIVISOR",
    "DIV_RI": "DIVISOR",
    "DC_RI": "DIVISOR",
    "ISOLADOR": "ISOLADOR",
}

_CORES_APTO = {
    r"\bAMAR\b": "AMARELO",
    r"\bAMARELO\b": "AMARELO",
    r"\bVERM\b": "VERMELHO",
    r"\bVERMELHO\b": "VERMELHO",
    r"\bAZUL\b": "AZUL",
    r"\bVERD\b": "VERDE",
    r"\bVERDE\b": "VERDE",
    r"\bBRANC\b": "BRANCO",
    r"\bBRANCO\b": "BRANCO",
    r"\bPRET\b": "PRETO",
    r"\bPRETO\b": "PRETO",
    r"\bROX\b": "ROXO",
    r"\bROXO\b": "ROXO",
    r"\bLAR\b": "LARANJA",
    r"\bLARANJA\b": "LARANJA",
}

CIDADES_CONHECIDAS = {
    "SALVADOR",
    "FEIRA DE SANTANA",
    "ALAGOINHAS",
    "FEIRA",
    "SSA",
    "FSA",
    "ALH",
}


# =============================================================================
# PERSISTÊNCIA LOCAL (CONFIGURAÇÕES E BASE ZTEC)
# =============================================================================

def garantir_pasta_dados():
    os.makedirs(PASTA_DADOS, exist_ok=True)


def carregar_config() -> dict:
    garantir_pasta_dados()
    if os.path.exists(ARQUIVO_CONFIG_LOCAL):
        try:
            with open(ARQUIVO_CONFIG_LOCAL, "r", encoding="utf-8") as f:
                salva = json.load(f)
            cfg = CONFIG_PADRAO.copy()
            cfg.update(salva)
            return cfg
        except Exception:
            pass
    return json.loads(json.dumps(CONFIG_PADRAO))


def salvar_config(config: dict):
    garantir_pasta_dados()
    with open(ARQUIVO_CONFIG_LOCAL, "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)


def carregar_ztec_local() -> pd.DataFrame:
    garantir_pasta_dados()
    if os.path.exists(ARQUIVO_ZTEC_LOCAL):
        df = pd.read_csv(ARQUIVO_ZTEC_LOCAL, dtype=str).fillna("")
        if COL_ZTEC_COD in df.columns and COL_ZTEC_NOME in df.columns:
            return df[[COL_ZTEC_COD, COL_ZTEC_NOME]]
    return pd.DataFrame(columns=[COL_ZTEC_COD, COL_ZTEC_NOME])


def salvar_ztec_local(df_ztec: pd.DataFrame):
    garantir_pasta_dados()
    df_limpo = df_ztec[[COL_ZTEC_COD, COL_ZTEC_NOME]].copy()
    df_limpo[COL_ZTEC_COD] = df_limpo[COL_ZTEC_COD].astype(str).str.strip().str.upper()
    df_limpo[COL_ZTEC_NOME] = df_limpo[COL_ZTEC_NOME].astype(str).str.strip()
    df_limpo = df_limpo[df_limpo[COL_ZTEC_COD] != ""].drop_duplicates(subset=[COL_ZTEC_COD], keep="last")
    df_limpo.to_csv(ARQUIVO_ZTEC_LOCAL, index=False, encoding="utf-8")


def ler_ztec_upload(file_bytes: bytes) -> pd.DataFrame:
    df = pd.read_excel(io.BytesIO(file_bytes))
    df.columns = df.columns.str.strip()
    for col in (COL_ZTEC_COD, COL_ZTEC_NOME):
        if col not in df.columns:
            raise ValueError(f"Coluna '{col}' não encontrada no arquivo Ztec.")
    df = df[[COL_ZTEC_COD, COL_ZTEC_NOME]].copy()
    df[COL_ZTEC_COD] = df[COL_ZTEC_COD].astype(str).str.strip().str.upper()
    df[COL_ZTEC_NOME] = df[COL_ZTEC_NOME].astype(str).str.strip()
    df = df[df[COL_ZTEC_COD].notna() & (df[COL_ZTEC_COD] != "") & (df[COL_ZTEC_COD] != "NAN")]
    return df.drop_duplicates(subset=[COL_ZTEC_COD], keep="last").reset_index(drop=True)


def ztec_df_para_mapa(df_ztec: pd.DataFrame) -> dict:
    if df_ztec is None or df_ztec.empty:
        return {}
    return dict(
        zip(
            df_ztec[COL_ZTEC_COD].astype(str).str.strip().str.upper(),
            df_ztec[COL_ZTEC_NOME].astype(str).str.strip(),
        )
    )


# =============================================================================
# UTILITÁRIOS COMUNS DE LEITURA E NORMALIZAÇÃO
# =============================================================================

def limpar_codigo(valor) -> str:
    v = str(valor).strip()
    return v[:-2] if v.endswith(".0") else v


def _norm_desc(texto) -> str:
    return re.sub(r"\s+", " ", str(texto)).strip().upper()


def converter_numero_br(serie: pd.Series) -> pd.Series:
    """Converte números em formato BR (ex: '1.346,00' ou '240,00') ou padrão para float."""
    def _parse(val):
        if pd.isna(val):
            return 0.0
        if isinstance(val, (int, float)):
            return float(val)
        s = str(val).strip()
        if not s or s.upper() == "NAN":
            return 0.0
        if "," in s:
            s = s.replace(".", "").replace(",", ".")
        try:
            return float(s)
        except ValueError:
            return 0.0

    return serie.map(_parse)


def filtrar_nao_serializados(df: pd.DataFrame) -> pd.DataFrame:
    """Remove materiais serializados (linhas com 'Cód. Compl.' ou 'Código Complementar' preenchido)."""
    for col in (COL_COD_COMPL, "Código Complementar"):
        if col in df.columns:
            val = df[col].fillna("").astype(str).str.strip()
            mask_nao_serial = val.isin(["", "-", "nan", "NAN", "None"])
            df = df[mask_nao_serial].copy()
    return df


def ler_planilha_robusta_bytes(file_bytes: bytes, colunas_alvo: list[str], nome_desc: str = "arquivo") -> tuple[pd.DataFrame, str]:
    xls = pd.ExcelFile(io.BytesIO(file_bytes))
    for nome_aba in xls.sheet_names:
        for pular in range(15):
            kwargs = {"sheet_name": nome_aba}
            if pular:
                kwargs["skiprows"] = pular
            df = pd.read_excel(xls, **kwargs)
            df.columns = df.columns.str.strip()
            if all(col in df.columns for col in colunas_alvo):
                info = f"{nome_desc}: aba '{nome_aba}' (skiprows={pular}) — {len(df)} linhas"
                return df, info

    raise ValueError(
        f"Colunas obrigatórias {colunas_alvo} não encontradas em nenhuma aba de '{nome_desc}'."
    )


def aplicar_mapa_ztec(df_p: pd.DataFrame, mapa_ztec: dict) -> tuple[pd.DataFrame, list[str]]:
    df = df_p.copy()
    nao_encontrados = []

    if COL_TECNICO_COD in df.columns and mapa_ztec:
        codigos = df[COL_TECNICO_COD].astype(str).str.strip().str.upper()
        nomes_mapeados = codigos.map(mapa_ztec)
        faltantes = codigos[nomes_mapeados.isna() & (codigos != "") & (codigos != "NAN")].unique()
        nao_encontrados = sorted(faltantes)

        if COL_NOME not in df.columns:
            df[COL_NOME] = pd.NA
        df[COL_NOME] = nomes_mapeados.where(nomes_mapeados.notna(), df[COL_NOME])

    return df, nao_encontrados


def detectar_colunas_cidade_tecnico(df_p: pd.DataFrame) -> tuple[str, str]:
    candidatas = [
        c for c in df_p.columns
        if "Munic" in str(c) or "Cidade" in str(c) or "Nome" in str(c)
    ]
    col_cidade = None
    col_tecnico = None

    for c in candidatas:
        vals = set(df_p[c].astype(str).str.upper().str.strip().unique())
        if vals & CIDADES_CONHECIDAS:
            col_cidade = c
        else:
            col_tecnico = c

    if col_cidade is None:
        col_cidade = next((c for c in df_p.columns if "Munic" in str(c) or "Cidade" in str(c)), COL_CIDADE)
    if col_tecnico is None:
        col_tecnico = COL_NOME

    return col_cidade, col_tecnico


def unificar_materiais(df: pd.DataFrame, col_cod: str, col_desc: str, materiais_mesmo_item: list[dict], upper_padrao: bool = False) -> pd.DataFrame:
    df = df.copy()
    desc_norm = df[col_desc].map(_norm_desc)
    for item in materiais_mesmo_item:
        nomes = {_norm_desc(item["padrao"])} | {_norm_desc(v) for v in item.get("variantes", [])}
        mask = desc_norm.isin(nomes)
        if mask.any():
            df.loc[mask, col_cod] = str(item["codigo"]).strip()
            df.loc[mask, col_desc] = item["padrao"].upper() if upper_padrao else item["padrao"]
    return df


# =============================================================================
# MÓDULO 1 — SALDO REAL (Lógica do robo_saldo_real.py)
# =============================================================================

def executar_saldo_real(
    bytes_analitico: bytes,
    bytes_volante: bytes,
    mapa_ztec: dict,
    config: dict,
    threshold_desc: int = 75,
    threshold_tec: int = 90,
) -> dict:
    df_v, info_v = ler_planilha_robusta_bytes(
        bytes_volante,
        [COL_NOME_EQUIPE, COL_COD_MATERIAL, COL_DESC_MATERIAL, COL_SALDO],
        "Saldo Volante",
    )
    df_p, info_p = ler_planilha_robusta_bytes(
        bytes_analitico,
        [COL_MATERIAL, COL_DESCRICAO, COL_QUANTIDADE],
        "Relatório Analítico",
    )

    df_v = filtrar_nao_serializados(df_v)
    df_p = filtrar_nao_serializados(df_p)

    df_p, ztec_faltantes = aplicar_mapa_ztec(df_p, mapa_ztec)
    col_cidade, col_tecnico = detectar_colunas_cidade_tecnico(df_p)

    cid = str(df_p[col_cidade].iloc[0]).upper() if col_cidade in df_p.columns and not df_p.empty else ""
    sigla = "OUTRA"
    if "SALVADOR" in cid:
        sigla = "SSA"
    elif "FEIRA" in cid:
        sigla = "FSA"
    elif "ALAGOINHAS" in cid:
        sigla = "ALH"

    subs = config.get("subs_tecnicos", {})
    subs_cod = config.get("subs_cod", {})
    lims = {str(k): float(v) for k, v in config.get("lims", {}).items()}
    mesmo_item = config.get("materiais_mesmo_item", [])

    tv, mv, dv, sv = COL_NOME_EQUIPE, COL_COD_MATERIAL, COL_DESC_MATERIAL, COL_SALDO
    tp, mp, dp, qp = col_tecnico, COL_MATERIAL, COL_DESCRICAO, COL_QUANTIDADE

    df_v[tv] = df_v[tv].astype(str).str.strip().str.upper().replace(subs)
    df_v[mv] = df_v[mv].astype(str).str.strip().str.replace(r"\.0$", "", regex=True).replace(subs_cod)
    df_v[dv] = df_v[dv].astype(str).str.strip().str.upper()

    df_p[tp] = df_p[tp].astype(str).str.strip().str.upper().replace(subs)
    df_p[mp] = df_p[mp].astype(str).str.strip().str.replace(r"\.0$", "", regex=True).replace(subs_cod)
    df_p[dp] = df_p[dp].astype(str).str.strip().str.upper()

    df_v[sv] = converter_numero_br(df_v[sv])
    df_p[qp] = converter_numero_br(df_p[qp])

    df_v = unificar_materiais(df_v, mv, dv, mesmo_item, upper_padrao=True)
    df_p = unificar_materiais(df_p, mp, dp, mesmo_item, upper_padrao=True)

    dic_m = df_v.drop_duplicates(subset=[dv])[[dv, mv]].set_index(dv).to_dict()[mv]
    df_v[mv] = df_v[dv].map(dic_m).fillna(df_v[mv])
    df_p[mp] = df_p[dp].map(dic_m).fillna(df_p[mp])

    df_v = df_v.groupby([tv, mv, dv], as_index=False).agg({sv: "sum"})

    ofc = list(dic_m.keys())
    materiais_corrigidos = []
    if ofc:
        for i, row in df_p.iterrows():
            desc = row[dp]
            if not isinstance(desc, str) or desc in ("NAN", ""):
                continue
            if desc not in ofc:
                mt = process.extractOne(desc, ofc, scorer=fuzz.token_set_ratio)
                if mt and mt[1] >= threshold_desc:
                    df_p.at[i, dp] = mt[0]
                    df_p.at[i, mp] = dic_m[mt[0]]
                    materiais_corrigidos.append({
                        "Original": desc,
                        "Unificado para": mt[0],
                        "Score": round(float(mt[1]), 1),
                    })

    tec_v = [t for t in df_v[tv].unique() if isinstance(t, str) and t not in ("NAN", "")]
    tec_p_unicos = df_p[tp].unique()
    subs_tec = {}
    tecnicos_unificados = []
    if tec_v:
        for t in tec_p_unicos:
            if not isinstance(t, str) or t in ("NAN", ""):
                continue
            if t not in tec_v:
                mt = process.extractOne(t, tec_v, scorer=fuzz.token_set_ratio)
                if mt and mt[1] >= threshold_tec:
                    subs_tec[t] = mt[0]
                    tecnicos_unificados.append({
                        "Analítico": t,
                        "Volante": mt[0],
                        "Score": round(float(mt[1]), 1),
                    })
    if subs_tec:
        df_p[tp] = df_p[tp].replace(subs_tec)

    df_v["K"] = df_v[tv] + "-" + df_v[mv]
    df_p["K"] = df_p[tp] + "-" + df_p[mp]

    df_pa = df_p.groupby("K", as_index=False).agg({qp: "sum", dp: "first", tp: "first", mp: "first"})

    df_f = pd.merge(df_v, df_pa, on="K", how="outer")
    df_f[tv] = df_f[tv].fillna(df_f[tp])
    df_f[mv] = df_f[mv].fillna(df_f[mp])
    df_f[dv] = df_f[dv].replace("NAN", np.nan).fillna(df_f[dp]).fillna("SEM DESCRIÇÃO NO SISTEMA")
    df_f[sv] = df_f[sv].fillna(0)
    df_f[qp] = df_f[qp].fillna(0)
    df_f["SR"] = df_f[sv] - df_f[qp]

    dfr = df_f[[tv, mv, dv, sv, qp, "SR"]].rename(
        columns={
            tv: "TÉCNICO",
            mv: "CÓD. MATERIAL",
            dv: "DESCRIÇÃO",
            sv: "SALDO VOLANTE",
            qp: "PENDENTE",
            "SR": "SALDO REAL",
        }
    )
    dfr = dfr.sort_values(by=["TÉCNICO", "DESCRIÇÃO"]).reset_index(drop=True)

    def _classificar(row):
        sr = row["SALDO REAL"]
        cod = str(row["CÓD. MATERIAL"])
        if sr < 0:
            return "Negativo"
        if cod in lims and sr >= lims[cod]:
            return "Acima do Limite"
        return "Normal"

    dfr["ALERTA"] = dfr.apply(_classificar, axis=1)

    return {
        "df": dfr,
        "sigla": sigla,
        "ztec_faltantes": ztec_faltantes,
        "tecnicos_unificados": tecnicos_unificados,
        "materiais_corrigidos": materiais_corrigidos,
        "lims": lims,
        "infos": [info_v, info_p],
    }


def gerar_excel_saldo_real_bytes(dfr: pd.DataFrame, lims: dict) -> bytes:
    df_export = dfr[["TÉCNICO", "CÓD. MATERIAL", "DESCRIÇÃO", "SALDO VOLANTE", "PENDENTE", "SALDO REAL"]].copy()
    buf = io.BytesIO()

    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df_export.to_excel(writer, index=False, sheet_name="Saldo Real")
        ws = writer.sheets["Saldo Real"]
        ws.sheet_view.showGridLines = False

        az = PatternFill("solid", fgColor="002060")
        am = PatternFill("solid", fgColor="FFCC00")
        fb = Font(color="FFFFFF", bold=True)
        fv = Font(color="FF0000", bold=True)
        fp = Font(bold=True)
        ce = Alignment(horizontal="center", vertical="center")
        contorno = Side(style="thin")
        bo = Border(left=contorno, right=contorno, top=contorno, bottom=contorno)

        for c in ws[1]:
            c.fill = az
            c.font = fb
            c.alignment = ce
            c.border = bo

        for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
            cod = str(row[1].value)
            sr = row[5].value
            for c in row:
                if c.value not in ["", None]:
                    c.border = bo
                    if c.column_letter in ["B", "D", "E", "F"]:
                        c.alignment = ce
            if isinstance(sr, (int, float)):
                if sr < 0:
                    row[5].font = fv
                if cod in lims and sr >= lims[cod]:
                    row[5].fill = am
                    row[5].font = fp

        ws.freeze_panes = "A2"
        if len(df_export) > 0:
            ws.auto_filter.ref = ws.dimensions

        for col in ws.columns:
            max_len = max((len(str(c.value)) for c in col if c.value is not None), default=10)
            ws.column_dimensions[get_column_letter(col[0].column)].width = min(max_len + 3, 60)

    buf.seek(0)
    return buf.getvalue()


# =============================================================================
# MÓDULO 2 — AJUSTE DE LANÇAMENTOS (Lógica do corrigir_saldos.py)
# =============================================================================

def familia_de(descricao: str):
    if not descricao:
        return None
    partes = str(descricao).split()
    if not partes:
        return None
    return SINONIMOS.get(partes[0].upper())


def _normalizar_apto(desc: str) -> tuple[str, str, str]:
    d = str(desc).upper().strip()
    d = re.sub(r"\bTIPO\b", "", d)
    d = re.sub(r"\b[A-Z]{1,3}\d{2,4}\b", "", d)
    d = re.sub(r"[.\-/]", " ", d)
    d = re.sub(r"\b(?:NUM|NR|N\.?)\s*(\d+)\b", r"\1", d)
    for pat, cor in _CORES_APTO.items():
        d = re.sub(pat, cor, d)
    d = re.sub(r"\s+", " ", d).strip()

    num_m = re.search(r"\b(\d+)\b", d)
    cor_m = re.search(r"\b(AMARELO|VERMELHO|AZUL|VERDE|BRANCO|PRETO|ROXO|LARANJA)\b", d)
    return d, (num_m.group(1) if num_m else ""), (cor_m.group(1) if cor_m else "")


def _e_apto(desc: str) -> bool:
    return bool(re.match(r"MARCADOR\s+APTO", str(desc).upper().strip()))


def _score_apto(desc_a: str, desc_b: str) -> float:
    chave_a, num_a, _ = _normalizar_apto(desc_a)
    chave_b, num_b, _ = _normalizar_apto(desc_b)
    if num_a and num_b and num_a != num_b:
        return 0.0
    return difflib.SequenceMatcher(None, chave_a, chave_b).ratio()


def _match_apto(desc_lancada: str, descricoes_tecnico: dict):
    melhor_score = 0.0
    melhor = None
    for desc_est, cod_est in descricoes_tecnico.items():
        if not _e_apto(desc_est):
            continue
        score = _score_apto(desc_lancada, desc_est)
        if score > melhor_score:
            melhor_score = score
            melhor = (cod_est, desc_est)
    return melhor if melhor_score >= 0.75 else None


def _construir_indices(df2: pd.DataFrame) -> tuple[dict, dict]:
    saldos = {}
    descricoes_tecnico = {}
    for _, row in df2.iterrows():
        tecnico = str(row[COL_NOME_EQUIPE]).strip().upper()
        cod = row[COL_COD_MATERIAL]
        desc = str(row[COL_DESC_MATERIAL]).strip()
        saldo = float(row[COL_SALDO])

        saldos[(tecnico, cod)] = saldos.get((tecnico, cod), 0.0) + saldo
        descricoes_tecnico.setdefault(tecnico, {})[desc] = cod
    return saldos, descricoes_tecnico


def _montar_opcoes(tecnico, cod_lancado, desc_lancada, saldos, descricoes_tecnico, config):
    opcoes = []
    familia = familia_de(desc_lancada)
    descs_tecnico = descricoes_tecnico.get(tecnico, {})
    desc_lancada_upper = str(desc_lancada).upper()

    familias_livres = set(config.get("familias_substituicao_livre", []))
    grupos_eq = [set(g) for g in config.get("grupos_equivalentes", [])]
    regras_kw = config.get("regras_palavra_chave", [])

    if (tecnico, cod_lancado) in saldos:
        opcoes.append((cod_lancado, desc_lancada))

    for grupo in grupos_eq:
        if cod_lancado in grupo:
            for cod_eq in sorted(grupo):
                if cod_eq != cod_lancado and saldos.get((tecnico, cod_eq), 0) > 0:
                    desc_eq = next((d for d, c in descs_tecnico.items() if c == cod_eq), desc_lancada)
                    opcoes.append((cod_eq, desc_eq))

    if (tecnico, cod_lancado) not in saldos and familia not in familias_livres:
        if _e_apto(desc_lancada):
            match_apto = _match_apto(desc_lancada, descs_tecnico)
            if match_apto:
                opcoes.append(match_apto)
        else:
            for chave in regras_kw:
                if chave.upper() in desc_lancada_upper:
                    for desc_est, cod_est in descs_tecnico.items():
                        if chave.upper() in desc_est.upper() and saldos.get((tecnico, cod_est), 0) > 0:
                            opcoes.append((cod_est, desc_est))
                    break

        if not opcoes:
            descs_disponiveis = list(descs_tecnico.keys())
            matches = difflib.get_close_matches(desc_lancada, descs_disponiveis, n=1, cutoff=0.85)
            if matches:
                m = matches[0]
                opcoes.append((descs_tecnico[m], m))

    if familia in familias_livres:
        for desc_est, cod_est in descs_tecnico.items():
            if familia_de(desc_est) == familia and saldos.get((tecnico, cod_est), 0) > 0:
                opcoes.append((cod_est, desc_est))

    return opcoes


def gerar_df_padrao(df_aprovados: pd.DataFrame) -> pd.DataFrame:
    df_padrao = pd.DataFrame()
    if df_aprovados.empty:
        return pd.DataFrame(
            columns=[
                "Contrato Cliente",
                "OS",
                "Data",
                "Código do Material",
                "Código Complementar",
                "Quantidade Aplicada",
            ]
        )
    col_contrato = "Contrato" if "Contrato" in df_aprovados.columns else "Contrato Cliente"
    df_padrao["Contrato Cliente"] = df_aprovados[col_contrato] if col_contrato in df_aprovados.columns else ""
    df_padrao["OS"] = ""
    df_padrao["Data"] = df_aprovados[COL_DATA] if COL_DATA in df_aprovados.columns else ""
    df_padrao["Código do Material"] = df_aprovados[COL_MATERIAL]
    df_padrao["Código Complementar"] = "-"
    df_padrao["Quantidade Aplicada"] = df_aprovados[COL_QUANTIDADE]
    return df_padrao


def _detectar_coluna_status(df: pd.DataFrame) -> str | None:
    for col in df.columns:
        if str(col).strip().lower() == "status":
            return col
    return None


def _eh_status_3(valor) -> bool:
    if pd.isna(valor):
        return False
    s = str(valor).strip()
    if s.endswith(".0"):
        s = s[:-2]
    return s == "3" or bool(re.match(r"^3(?:\s*[-–]|$)", s))


def _normalizar_sigla_cidade(valor_cidade) -> str:
    c = str(valor_cidade or "").strip().upper()
    if "SALVADOR" in c or c == "SSA":
        return "SSA"
    if "FEIRA" in c or c == "FSA":
        return "FSA"
    if "ALAGOINHAS" in c or c == "ALH":
        return "ALH"
    return ""


def _obter_limite_status3(cod_lancado: str, desc_lancada: str, sigla_cidade: str, config: dict) -> float | None:
    if not sigla_cidade:
        return None
    regras_s3 = config.get("limites_status3", CONFIG_PADRAO["limites_status3"])
    por_codigo = regras_s3.get("por_codigo", {})

    # Regra específica de Alagoinhas: no máximo 1 cabo precon quando Status == 3
    if sigla_cidade == "ALH":
        desc_up = str(desc_lancada or "").upper()
        if re.search(r"PR[EÉ]\s*-?\s*CON", desc_up):
            lim_precon = float(regras_s3.get("alh_precon_limite", 1))
            return lim_precon if lim_precon > 0 else None

    # Busca pelo código direto ou por equivalentes/substituições configuradas
    cods_busca = [str(cod_lancado).strip()]
    subs_cod = config.get("subs_cod", {})
    if cods_busca[0] in subs_cod:
        cods_busca.append(str(subs_cod[cods_busca[0]]).strip())
    for grupo in config.get("grupos_equivalentes", []):
        if cods_busca[0] in grupo:
            for c_eq in grupo:
                if c_eq not in cods_busca:
                    cods_busca.append(str(c_eq).strip())

    for cod in cods_busca:
        if cod in por_codigo:
            lim_val = por_codigo[cod].get(sigla_cidade)
            if lim_val is not None and float(lim_val) > 0:
                return float(lim_val)
            return None
    return None


def executar_ajuste_saldos(
    bytes_analitico: bytes,
    bytes_volante: bytes,
    mapa_ztec: dict,
    config: dict,
) -> dict:
    df1, info1 = ler_planilha_robusta_bytes(
        bytes_analitico,
        [COL_MATERIAL, COL_QUANTIDADE, COL_DESCRICAO],
        "Lançamentos (Analítico)",
    )
    df2, info2 = ler_planilha_robusta_bytes(
        bytes_volante,
        [COL_COD_MATERIAL, COL_SALDO, COL_NOME_EQUIPE, COL_DESC_MATERIAL],
        "Saldo Volante",
    )

    df1 = filtrar_nao_serializados(df1)
    df2 = filtrar_nao_serializados(df2)

    if df1.empty:
        raise ValueError("A planilha de lançamentos está vazia.")
    if df2.empty:
        raise ValueError("A planilha de saldos está vazia.")

    df1, ztec_faltantes = aplicar_mapa_ztec(df1, mapa_ztec)
    col_cidade, col_tecnico = detectar_colunas_cidade_tecnico(df1)

    if COL_DATA in df1.columns:
        df1[COL_DATA] = pd.to_datetime(df1[COL_DATA], errors="coerce")
        df1 = df1.sort_values(COL_DATA, kind="stable").reset_index(drop=True)

    subs = config.get("subs_tecnicos", {})
    mesmo_item = config.get("materiais_mesmo_item", [])

    df1[COL_MATERIAL] = df1[COL_MATERIAL].apply(limpar_codigo)
    df2[COL_COD_MATERIAL] = df2[COL_COD_MATERIAL].apply(limpar_codigo)

    df1[COL_QUANTIDADE] = converter_numero_br(df1[COL_QUANTIDADE])
    df2[COL_SALDO] = converter_numero_br(df2[COL_SALDO])

    df1[col_tecnico] = df1[col_tecnico].astype(str).str.strip().str.upper().replace(subs)
    df2[COL_NOME_EQUIPE] = df2[COL_NOME_EQUIPE].astype(str).str.strip().str.upper().replace(subs)
    df1[COL_DESCRICAO] = df1[COL_DESCRICAO].astype(str).str.strip()

    df1 = unificar_materiais(df1, COL_MATERIAL, COL_DESCRICAO, mesmo_item, upper_padrao=False)
    df2 = unificar_materiais(df2, COL_COD_MATERIAL, COL_DESC_MATERIAL, mesmo_item, upper_padrao=False)

    saldos, descricoes_tecnico = _construir_indices(df2)
    qtd_combinacoes = len(saldos)

    col_status = _detectar_coluna_status(df1)

    new_rows = []
    for _, row in df1.iterrows():
        tecnico = row[col_tecnico]
        cod_lancado = row[COL_MATERIAL]
        desc_lancada = row[COL_DESCRICAO]
        qtd_pendente = float(row[COL_QUANTIDADE])
        qtd_retida = 0.0

        # Regra Status 3: reduz a quantidade para o limite da cidade antes de abater do saldo volante
        if col_status is not None and _eh_status_3(row[col_status]):
            sigla_cid = _normalizar_sigla_cidade(row[col_cidade]) if col_cidade in df1.columns else ""
            lim_s3 = _obter_limite_status3(cod_lancado, desc_lancada, sigla_cid, config)
            if lim_s3 is not None and qtd_pendente > lim_s3:
                qtd_retida = qtd_pendente - lim_s3
                qtd_pendente = lim_s3

        opcoes = _montar_opcoes(tecnico, cod_lancado, desc_lancada, saldos, descricoes_tecnico, config)
        primeira_linha = True

        for cod_at, desc_at in opcoes:
            if qtd_pendente <= 0:
                break
            s_disp = saldos.get((tecnico, cod_at), 0.0)
            if s_disp <= 0:
                continue
            usar = min(qtd_pendente, s_disp)
            saldos[(tecnico, cod_at)] -= usar
            qtd_pendente -= usar

            r = row.copy()
            r[COL_MATERIAL] = cod_at
            r[COL_DESCRICAO] = desc_at
            r[COL_QUANTIDADE] = usar
            r["Status_Saldo"] = "OK"
            r["Ajustado"] = "Sim" if cod_at != cod_lancado else "Não"
            r["Retido_Status3"] = qtd_retida if primeira_linha else 0.0
            primeira_linha = False
            new_rows.append(r)

        if qtd_pendente > 0:
            cod_fallback = opcoes[0][0] if opcoes else cod_lancado
            desc_fallback = opcoes[0][1] if opcoes else desc_lancada

            r = row.copy()
            r[COL_MATERIAL] = cod_fallback
            r[COL_DESCRICAO] = desc_fallback
            r[COL_QUANTIDADE] = qtd_pendente
            r["Status_Saldo"] = "Sem Saldo"
            r["Ajustado"] = "Sim" if cod_fallback != cod_lancado else "Não"
            r["Retido_Status3"] = qtd_retida if primeira_linha else 0.0
            primeira_linha = False
            new_rows.append(r)

    df_final = pd.DataFrame(new_rows)
    df_aprovados = df_final[df_final["Status_Saldo"] == "OK"].copy() if not df_final.empty else pd.DataFrame()
    df_padrao = gerar_df_padrao(df_aprovados)

    resumo_cidades = []
    sem_cidade = 0
    if not df_final.empty and col_cidade in df_final.columns:
        validos = df_final[df_final[col_cidade].notna()].copy()
        sem_cidade = len(df_final) - len(validos)
        validos[col_cidade] = validos[col_cidade].astype(str).str.strip()
        for cidade, grp in validos.groupby(col_cidade):
            total = len(grp)
            ss = int((grp["Status_Saldo"] == "Sem Saldo").sum())
            ok = total - ss
            resumo_cidades.append({
                "Cidade": cidade,
                "Total": total,
                "Com Saldo (OK)": ok,
                "Sem Saldo": ss,
                "% Atendido": round((ok / total * 100) if total else 0.0, 1),
            })

    return {
        "df_final": df_final,
        "df_padrao": df_padrao,
        "resumo_cidades": pd.DataFrame(resumo_cidades),
        "col_cidade": col_cidade,
        "col_tecnico": col_tecnico,
        "sem_cidade": sem_cidade,
        "ztec_faltantes": ztec_faltantes,
        "qtd_combinacoes": qtd_combinacoes,
        "infos": [info1, info2],
    }


# =============================================================================
# EXPORTADORES EXCEL DO MÓDULO 2 (EM MEMÓRIA)
# =============================================================================

_BORDA = Border(
    left=Side(style="thin"),
    right=Side(style="thin"),
    top=Side(style="thin"),
    bottom=Side(style="thin"),
)


def _formatar_aba_ajuste(ws, df, statuses, idx_data):
    fill_cab = PatternFill(start_color="1F4E78", fill_type="solid")
    fill_ss = PatternFill(start_color="FFC7CE", fill_type="solid")
    font_cab = Font(color="FFFFFF", bold=True)

    cols = list(df.columns)
    for col_num in range(1, len(cols) + 1):
        cell = ws.cell(row=1, column=col_num)
        cell.fill = fill_cab
        cell.font = font_cab
        cell.alignment = Alignment(horizontal="center")
        cell.border = _BORDA

    for row_num, status in enumerate(statuses, start=2):
        for col_num in range(1, len(cols) + 1):
            cell = ws.cell(row=row_num, column=col_num)
            cell.border = _BORDA
            if status == "Sem Saldo":
                cell.fill = fill_ss
            if col_num == idx_data:
                cell.number_format = "DD/MM/YYYY"

    ws.freeze_panes = "A2"
    if len(df) > 0:
        ws.auto_filter.ref = ws.dimensions
    for col in ws.columns:
        max_len = max((len(str(c.value)) for c in col if c.value is not None), default=10)
        ws.column_dimensions[col[0].column_letter].width = min(max_len + 2, 60)


def _formatar_aba_padrao(ws, df_padrao, idx_data):
    fill_cab = PatternFill(start_color="1F4E78", fill_type="solid")
    font_cab = Font(color="FFFFFF", bold=True)

    cols = list(df_padrao.columns)
    for col_num in range(1, len(cols) + 1):
        cell = ws.cell(row=1, column=col_num)
        cell.fill = fill_cab
        cell.font = font_cab
        cell.alignment = Alignment(horizontal="center")
        cell.border = _BORDA

    for row_num in range(2, len(df_padrao) + 2):
        for col_num in range(1, len(cols) + 1):
            cell = ws.cell(row=row_num, column=col_num)
            cell.border = _BORDA
            if col_num == idx_data:
                cell.number_format = "DD/MM/YYYY"

    ws.freeze_panes = "A2"
    if len(df_padrao) > 0:
        ws.auto_filter.ref = ws.dimensions
    for col in ws.columns:
        max_len = max((len(str(c.value)) for c in col if c.value is not None), default=10)
        ws.column_dimensions[col[0].column_letter].width = min(max_len + 2, 60)


def gerar_excel_cidade_bytes(df_cidade: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    cols_drop = [c for c in ("Status_Saldo", "Ajustado", "Retido_Status3") if c in df_cidade.columns]
    df_export = df_cidade.drop(columns=cols_drop)
    statuses = df_cidade["Status_Saldo"].tolist()
    df_padrao = gerar_df_padrao(df_cidade[df_cidade["Status_Saldo"] == "OK"].copy())

    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df_export.to_excel(writer, index=False, sheet_name="Lançamentos")
        cols1 = list(df_export.columns)
        idx_data1 = cols1.index(COL_DATA) + 1 if COL_DATA in cols1 else -1
        _formatar_aba_ajuste(writer.sheets["Lançamentos"], df_export, statuses, idx_data1)

        df_padrao.to_excel(writer, index=False, sheet_name="Planilha Padrão")
        cols2 = list(df_padrao.columns)
        idx_data2 = cols2.index("Data") + 1 if "Data" in cols2 else -1
        _formatar_aba_padrao(writer.sheets["Planilha Padrão"], df_padrao, idx_data2)

    buf.seek(0)
    return buf.getvalue()


def gerar_excel_padrao_bytes(df_padrao: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df_padrao.to_excel(writer, index=False, sheet_name="Planilha Padrão")
        cols = list(df_padrao.columns)
        idx_data = cols.index("Data") + 1 if "Data" in cols else -1
        _formatar_aba_padrao(writer.sheets["Planilha Padrão"], df_padrao, idx_data)
    buf.seek(0)
    return buf.getvalue()


def gerar_zip_cidades_bytes(df_final: pd.DataFrame, col_cidade: str) -> bytes:
    data_hoje = datetime.now().strftime("%d-%m-%Y")
    buf = io.BytesIO()
    df_valido = df_final[df_final[col_cidade].notna()].copy()
    df_valido[col_cidade] = df_valido[col_cidade].astype(str).str.strip()

    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for cidade, grp in df_valido.groupby(col_cidade):
            cidade_limpa = cidade.replace("/", "-")
            nome_arq = f"{cidade_limpa}_{data_hoje}.xlsx"
            zf.writestr(nome_arq, gerar_excel_cidade_bytes(grp))

    buf.seek(0)
    return buf.getvalue()
