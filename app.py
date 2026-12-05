import hmac
import json
import os
from datetime import datetime

import pandas as pd
import streamlit as st

import engine

st.set_page_config(
    page_title="Gestão de Saldos",
    layout="wide",
    initial_sidebar_state="expanded",
)

PRACAS = {
    "SSA": "Salvador (SSA)",
    "FSA": "Feira de Santana (FSA)",
    "ALH": "Alagoinhas (ALH)",
}

PASTA_PRACAS = os.path.join(engine.PASTA_DADOS, "pracas")

# =============================================================================
# ESTILO VISUAL CLEAN — PALETA INOVAR TELECOM (AZUL #262B5C + VERMELHO #B4282C)
# =============================================================================

st.markdown(
    """
    <style>
        /* Trava o tema claro independente da configuração do computador */
        :root, html, body, .stApp {
            color-scheme: light !important;
            background-color: #F7F8FA !important;
            color: #1E2238 !important;
        }
        /* Oculta o menu de configurações/tema do Streamlit no canto superior direito */
        #MainMenu {
            visibility: hidden !important;
            display: none !important;
        }
        [data-testid="stMainMenu"] {
            visibility: hidden !important;
            display: none !important;
        }

        /* Layout geral limpo e respirável */
        .block-container {
            padding-top: 1.5rem;
            padding-bottom: 2.5rem;
            max-width: 1440px;
        }

        /* Tabela limpa sem caixa pequena de scroll interno e com números centralizados */
        .inovar-table-wrap {
            width: 100%;
            overflow-x: auto;
            background-color: #FFFFFF;
            border: 1px solid #E4E7EE;
            border-radius: 10px;
            box-shadow: 0 1px 2px rgba(30, 34, 56, 0.03);
        }
        .inovar-table {
            width: 100%;
            border-collapse: collapse;
            font-size: 0.88rem;
            color: #1E2238;
        }
        .inovar-table thead th {
            background-color: #F1F4F9;
            color: #262B5C;
            font-weight: 700;
            padding: 10px 12px;
            border-bottom: 2px solid #D4DDEC;
            white-space: nowrap;
        }
        .inovar-table tbody td {
            padding: 8px 12px;
            border-bottom: 1px solid #EDF0F5;
            vertical-align: middle;
        }
        .inovar-table tbody tr:hover {
            background-color: #F8FAFD;
        }
        .inovar-table .col-left {
            text-align: left;
        }
        .inovar-table .col-center {
            text-align: center;
            font-variant-numeric: tabular-nums;
        }
        .inovar-table .cell-neg {
            background-color: #FDF2F2 !important;
            color: #9F1D22 !important;
            font-weight: 700;
        }
        .inovar-table .cell-lim {
            background-color: #FEF3C7 !important;
            color: #92400E !important;
            font-weight: 700;
        }

        /* Cabeçalho clean com assinatura visual da Inovar Telecom */
        .inovar-header {
            background-color: #FFFFFF;
            border: 1px solid #E4E7EE;
            border-left: 5px solid #262B5C;
            border-top: 2px solid #B4282C;
            border-radius: 12px;
            padding: 1.25rem 1.6rem;
            margin-bottom: 1.25rem;
            box-shadow: 0 1px 3px rgba(30, 34, 56, 0.04);
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 12px;
        }
        .inovar-header h1 {
            margin: 0;
            font-size: 1.55rem;
            font-weight: 700;
            color: #1E2238;
            letter-spacing: -0.01em;
        }
        .inovar-header p {
            margin: 0.25rem 0 0 0;
            font-size: 0.9rem;
            color: #5B627A;
        }
        .praca-badge {
            background-color: #EEF0F8;
            color: #262B5C;
            border: 1px solid #D3D7EA;
            padding: 6px 14px;
            border-radius: 999px;
            font-weight: 700;
            font-size: 0.88rem;
        }

        /* Cartão de login */
        .login-box {
            background-color: #FFFFFF;
            border: 1px solid #E4E7EE;
            border-top: 4px solid #262B5C;
            border-radius: 12px;
            padding: 1.8rem 1.6rem 1.2rem 1.6rem;
            box-shadow: 0 4px 16px rgba(30, 34, 56, 0.06);
            margin-bottom: 1rem;
            text-align: center;
        }
        .login-box h2 {
            margin: 0.4rem 0 0.25rem 0;
            font-size: 1.35rem;
            color: #1E2238;
        }
        .login-box p {
            margin: 0;
            font-size: 0.88rem;
            color: #5B627A;
        }

        /* Pílulas de status na barra lateral */
        .status-pill {
            display: inline-block;
            padding: 3px 10px;
            border-radius: 999px;
            font-size: 0.76rem;
            font-weight: 600;
            margin: 2px 4px 4px 0;
        }
        .pill-ok {
            background-color: #ECFDF3;
            color: #166534;
            border: 1px solid #BBF7D0;
        }
        .pill-parcial {
            background-color: #FEF3C7;
            color: #92400E;
            border: 1px solid #FDE68A;
        }
        .pill-pendente {
            background-color: #F7F8FA;
            color: #5B627A;
            border: 1px solid #E4E7EE;
        }
        .perfil-box {
            background-color: #FFFFFF;
            border: 1px solid #D4DDEC;
            border-radius: 10px;
            padding: 0.65rem 0.85rem;
            margin-bottom: 0.6rem;
            font-size: 0.84rem;
            color: #1E2238;
        }

        /* Cards de estado vazio (onboarding) */
        .step-card {
            background-color: #FFFFFF;
            border: 1px solid #E4E7EE;
            border-radius: 12px;
            padding: 1.25rem;
            height: 100%;
            box-shadow: 0 1px 2px rgba(30, 34, 56, 0.03);
        }
        .step-num {
            display: inline-flex;
            align-items: center;
            justify-content: center;
            width: 28px;
            height: 28px;
            border-radius: 50%;
            background-color: #EEF0F8;
            color: #262B5C;
            font-weight: 700;
            font-size: 0.85rem;
            margin-bottom: 0.6rem;
            border: 1px solid #D3D7EA;
        }
        .step-card h4 {
            margin: 0 0 0.35rem 0;
            font-size: 1rem;
            color: #1E2238;
        }
        .step-card p {
            margin: 0;
            font-size: 0.88rem;
            color: #5B627A;
            line-height: 1.45;
        }

        /* Cards de KPIs (Métricas) centralizados */
        [data-testid="stMetric"] {
            background-color: #FFFFFF;
            border: 1px solid #E4E7EE;
            border-radius: 10px;
            padding: 0.9rem 1.1rem;
            box-shadow: 0 1px 2px rgba(30, 34, 56, 0.03);
            text-align: center;
        }
        [data-testid="stMetricLabel"] {
            font-size: 0.82rem;
            color: #5B627A;
            font-weight: 600;
            justify-content: center;
        }
        [data-testid="stMetricLabel"] > div {
            justify-content: center;
            width: 100%;
        }
        [data-testid="stMetricValue"] {
            font-size: 1.55rem;
            color: #1E2238;
            font-weight: 700;
            justify-content: center;
        }
        [data-testid="stMetricValue"] > div {
            justify-content: center;
            width: 100%;
        }

        /* Abas com alta legibilidade e destaque em Azul Inovar */
        .stTabs [data-baseweb="tab-list"] {
            gap: 6px;
            background-color: #EFF1F6;
            padding: 5px;
            border-radius: 10px;
            border: 1px solid #E4E7EE;
        }
        .stTabs [data-baseweb="tab"] {
            border-radius: 8px;
            padding: 8px 16px;
            font-weight: 600;
            font-size: 0.92rem;
            color: #5B627A;
            background-color: transparent;
        }
        .stTabs [data-baseweb="tab"]:hover {
            color: #1E2238;
            background-color: #E4E7EE;
        }
        .stTabs [aria-selected="true"] {
            background-color: #FFFFFF !important;
            color: #262B5C !important;
            box-shadow: 0 1px 3px rgba(30, 34, 56, 0.08);
            border-bottom: 2px solid #B4282C !important;
        }

        /* Botões com hierarquia clara e identidade da marca */
        .stButton > button, .stDownloadButton > button {
            border-radius: 8px;
            font-weight: 600;
            padding: 0.5rem 1rem;
            transition: all 0.15s ease-in-out;
        }
        .stDownloadButton > button[kind="primary"],
        .stButton > button[kind="primary"] {
            background-color: #262B5C;
            color: #FFFFFF;
            border: 1px solid #262B5C;
        }
        .stDownloadButton > button[kind="primary"]:hover,
        .stButton > button[kind="primary"]:hover {
            background-color: #363D7D;
            border-color: #363D7D;
        }

        /* Barra lateral em azul suave harmonizado com o Azul Inovar (#262B5C) */
        [data-testid="stSidebar"] {
            background-color: #EBF0F8;
            border-right: 1px solid #D4DDEC;
        }
        [data-testid="stSidebar"] .block-container {
            padding-top: 1.1rem;
        }
        [data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] {
            background-color: #FFFFFF;
            border: 1px dashed #B8C6DF;
            border-radius: 10px;
        }
        [data-testid="stSidebar"] [data-testid="stExpander"] {
            background-color: #FFFFFF;
            border: 1px solid #D4DDEC;
            border-radius: 10px;
        }
        [data-testid="stSidebar"] [data-testid="stImage"] {
            background-color: #FFFFFF;
            padding: 8px 12px;
            border-radius: 10px;
            border: 1px solid #D4DDEC;
        }
        [data-testid="stSidebar"] hr {
            border-color: #D4DDEC;
        }

        /* Containers com borda para agrupamento de filtros */
        [data-testid="stVerticalBlockBorderWrapper"] {
            background-color: #FFFFFF;
            border-color: #E4E7EE !important;
            border-radius: 10px !important;
        }

        /* Legenda de cores das tabelas */
        .legend-row {
            display: flex;
            gap: 16px;
            flex-wrap: wrap;
            align-items: center;
            font-size: 0.83rem;
            color: #5B627A;
            margin: 0.25rem 0 0.6rem 0;
        }
        .legend-dot {
            display: inline-block;
            width: 11px;
            height: 11px;
            border-radius: 3px;
            margin-right: 6px;
            vertical-align: middle;
        }
    </style>
    """,
    unsafe_allow_html=True,
)


# =============================================================================
# AUTENTICAÇÃO E PERFIS (ADMIN vs VISUALIZADOR)
# =============================================================================

def _encontrar_logo() -> str | None:
    for nome in ("logo_inovar.jpg", "logo_inovar.png", "logo.png", "logo.jpg"):
        if os.path.exists(nome):
            return nome
    return None


def _carregar_usuarios() -> dict:
    """Carrega usuários do st.secrets (Streamlit Cloud ou .streamlit/secrets.toml)."""
    try:
        if "usuarios" in st.secrets:
            return {k: dict(v) for k, v in st.secrets["usuarios"].items()}
    except Exception:
        pass
    # Fallback apenas para testes locais caso secrets.toml não exista
    return {
        "admin": {"senha": "admin123", "perfil": "admin", "nome": "Administrador"},
        "consulta": {"senha": "consulta123", "perfil": "visualizador", "nome": "Visualização"},
    }


def _tela_login():
    _, col_centro, _ = st.columns([1.2, 1.3, 1.2])
    with col_centro:
        logo_path = _encontrar_logo()
        if logo_path:
            st.image(logo_path, use_container_width=True)
        st.markdown(
            """
            <div class="login-box">
                <h2>Controle de Estoque Volante</h2>
                <p>Informe seu usuário e senha para acessar o painel.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        with st.form("form_login", clear_on_submit=False):
            usuario = st.text_input("Usuário", placeholder="Ex: admin ou consulta").strip().lower()
            senha = st.text_input("Senha", type="password", placeholder="Digite sua senha")
            entrar = st.form_submit_button("Entrar", type="primary", use_container_width=True)

        if entrar:
            usuarios = _carregar_usuarios()
            dados_u = usuarios.get(usuario)
            if dados_u and hmac.compare_digest(str(senha), str(dados_u.get("senha", ""))):
                st.session_state["autenticado"] = True
                st.session_state["usuario_login"] = usuario
                st.session_state["usuario_nome"] = dados_u.get("nome", usuario)
                st.session_state["usuario_perfil"] = dados_u.get("perfil", "visualizador")
                st.rerun()
            else:
                st.error("Usuário ou senha inválidos.")


if not st.session_state.get("autenticado", False):
    _tela_login()
    st.stop()

EH_ADMIN = st.session_state.get("usuario_perfil") == "admin"


# =============================================================================
# PERSISTÊNCIA COMPARTILHADA DAS PLANILHAS POR PRAÇA (ADMIN -> VISUALIZADOR)
# =============================================================================

def _pasta_praca(cod: str) -> str:
    caminho = os.path.join(PASTA_PRACAS, cod)
    os.makedirs(caminho, exist_ok=True)
    return caminho


def salvar_arquivo_praca(cod: str, tipo: str, file_bytes: bytes, nome_arquivo: str):
    """Salva planilha em disco para que todos os visualizadores tenham acesso imediato."""
    pasta = _pasta_praca(cod)
    arq_path = os.path.join(pasta, f"{tipo}.xlsx")
    with open(arq_path, "wb") as f:
        f.write(file_bytes)

    meta_path = os.path.join(pasta, "meta.json")
    meta = {}
    if os.path.exists(meta_path):
        try:
            with open(meta_path, "r", encoding="utf-8") as f:
                meta = json.load(f)
        except Exception:
            meta = {}
    meta[f"{tipo}_nome"] = nome_arquivo
    meta[f"{tipo}_atualizado"] = datetime.now().strftime("%d/%m/%Y %H:%M")
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)


def carregar_arquivos_praca(cod: str) -> dict:
    pasta = _pasta_praca(cod)
    meta_path = os.path.join(pasta, "meta.json")
    meta = {}
    if os.path.exists(meta_path):
        try:
            with open(meta_path, "r", encoding="utf-8") as f:
                meta = json.load(f)
        except Exception:
            meta = {}

    res = {
        "analitico": None,
        "analitico_nome": meta.get("analitico_nome"),
        "analitico_atualizado": meta.get("analitico_atualizado"),
        "volante": None,
        "volante_nome": meta.get("volante_nome"),
        "volante_atualizado": meta.get("volante_atualizado"),
    }
    for tipo in ("analitico", "volante"):
        arq_path = os.path.join(pasta, f"{tipo}.xlsx")
        if os.path.exists(arq_path):
            with open(arq_path, "rb") as f:
                res[tipo] = f.read()
    return res


def limpar_arquivos_praca(cod: str):
    pasta = _pasta_praca(cod)
    for nome in ("analitico.xlsx", "volante.xlsx", "meta.json"):
        caminho = os.path.join(pasta, nome)
        if os.path.exists(caminho):
            os.remove(caminho)


# =============================================================================
# ESTADO INICIAL (Base ZTEC, Regras e Acumulador Consolidado)
# =============================================================================

if "config" not in st.session_state:
    st.session_state["config"] = engine.carregar_config()

if "df_ztec" not in st.session_state:
    st.session_state["df_ztec"] = engine.carregar_ztec_local()

if "consolidado_padrao" not in st.session_state:
    st.session_state["consolidado_padrao"] = pd.DataFrame(
        columns=[
            "Contrato Cliente",
            "OS",
            "Data",
            "Código do Material",
            "Código Complementar",
            "Quantidade Aplicada",
        ]
    )


# =============================================================================
# FUNÇÕES EM CACHE (evita reprocessar ao alternar entre SSA / FSA / ALH)
# =============================================================================

@st.cache_data(show_spinner=False)
def _rodar_saldo_real_cached(
    bytes_analitico: bytes,
    bytes_volante: bytes,
    mapa_ztec_json: str,
    config_json: str,
    th_desc: int,
    th_tec: int,
):
    return engine.executar_saldo_real(
        bytes_analitico,
        bytes_volante,
        json.loads(mapa_ztec_json),
        json.loads(config_json),
        threshold_desc=th_desc,
        threshold_tec=th_tec,
    )


@st.cache_data(show_spinner=False)
def _rodar_ajuste_cached(
    bytes_analitico: bytes,
    bytes_volante: bytes,
    mapa_ztec_json: str,
    config_json: str,
):
    return engine.executar_ajuste_saldos(
        bytes_analitico,
        bytes_volante,
        json.loads(mapa_ztec_json),
        json.loads(config_json),
    )


def _render_tabela_saldo_real_html(df_view: pd.DataFrame, lims: dict) -> str:
    """Renderiza a tabela de Saldo Real em HTML limpo, com números centralizados e sem caixa de scroll."""
    import html as _html

    linhas = []
    for _, row in df_view.iterrows():
        tec = _html.escape(str(row["TÉCNICO"]))
        cod = _html.escape(str(row["CÓD. MATERIAL"]))
        desc = _html.escape(str(row["DESCRIÇÃO"]))
        sv = f"{float(row['SALDO VOLANTE']):.0f}"
        pend = f"{float(row['PENDENTE']):.0f}"
        sr_val = float(row["SALDO REAL"])
        sr = f"{sr_val:.0f}"
        alerta = _html.escape(str(row["ALERTA"]))

        cls_sr = "col-center"
        if sr_val < 0:
            cls_sr = "col-center cell-neg"
        elif str(row["CÓD. MATERIAL"]) in lims and sr_val >= lims[str(row["CÓD. MATERIAL"])]:
            cls_sr = "col-center cell-lim"

        linhas.append(
            f"<tr>"
            f"<td class='col-left'>{tec}</td>"
            f"<td class='col-center'>{cod}</td>"
            f"<td class='col-left'>{desc}</td>"
            f"<td class='col-center'>{sv}</td>"
            f"<td class='col-center'>{pend}</td>"
            f"<td class='{cls_sr}'>{sr}</td>"
            f"<td class='col-center'>{alerta}</td>"
            f"</tr>"
        )

    corpo = "".join(linhas) if linhas else (
        "<tr><td colspan='7' class='col-center' style='padding:20px; color:#5B627A;'>"
        "Nenhum registro encontrado para os filtros selecionados.</td></tr>"
    )
    return (
        "<div class='inovar-table-wrap'>"
        "<table class='inovar-table'>"
        "<thead><tr>"
        "<th class='col-left'>TÉCNICO</th>"
        "<th class='col-center'>CÓD. MATERIAL</th>"
        "<th class='col-left'>DESCRIÇÃO</th>"
        "<th class='col-center'>SALDO VOLANTE</th>"
        "<th class='col-center'>PENDENTE</th>"
        "<th class='col-center'>SALDO REAL</th>"
        "<th class='col-center'>ALERTA</th>"
        "</tr></thead>"
        f"<tbody>{corpo}</tbody>"
        "</table></div>"
    )


def _render_estado_vazio(nome_modulo: str, nome_praca: str):
    if not EH_ADMIN:
        st.info(
            f"As planilhas de **{nome_praca}** ainda não foram carregadas pelo administrador. "
            f"Selecione outra praça na barra lateral ou aguarde a atualização."
        )
        return

    st.info(
        f"Envie as duas planilhas de **{nome_praca}** na barra lateral à esquerda para liberar **{nome_modulo}**.",
    )
    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown(
            """
            <div class="step-card">
                <div class="step-num">1</div>
                <h4>Relatório Analítico</h4>
                <p>Carregue a planilha de lançamentos pendentes (<code>planilha1</code> ou <code>relatorioanalitico</code>).</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c2:
        st.markdown(
            """
            <div class="step-card">
                <div class="step-num">2</div>
                <h4>Saldo Volante</h4>
                <p>Carregue a posição de estoque dos técnicos (<code>planilha2</code> ou <code>saldovolante</code>).</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c3:
        st.markdown(
            """
            <div class="step-card">
                <div class="step-num">3</div>
                <h4>Disponível para todos</h4>
                <p>Assim que você carregar <strong>SSA</strong>, <strong>FSA</strong> ou <strong>ALH</strong>, os perfis de visualização já conseguem consultar.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )


# =============================================================================
# BARRA LATERAL — PERFIL, SELETOR DE PRAÇA E CONTROLES DE ADMIN
# =============================================================================

with st.sidebar:
    logo_path = _encontrar_logo()
    if logo_path:
        st.image(logo_path, use_container_width=True)
    else:
        st.markdown("### GESTÃO DE SALDOS VOLANTE")

    perfil_label = "Administrador" if EH_ADMIN else "Visualização"
    st.markdown(
        f"""
        <div class="perfil-box">
            <strong>{st.session_state.get("usuario_nome", "")}</strong><br>
            <span style="color:#5B627A;">Perfil: {perfil_label}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if st.button("Sair", use_container_width=True):
        st.session_state["autenticado"] = False
        st.rerun()

    st.divider()

    st.markdown("**1. Cidade Ativa**")
    praca_ativa = st.radio(
        "Selecione a praça para visualizar ou carregar:",
        options=list(PRACAS.keys()),
        horizontal=True,
        key="praca_ativa",
        label_visibility="collapsed",
    )
    st.caption(f"Visualizando: **{PRACAS[praca_ativa]}**")

    # Carrega o status atual de todas as praças do disco compartilhado
    dados_pracas = {cod: carregar_arquivos_praca(cod) for cod in PRACAS}

    pills_html = []
    for cod in PRACAS:
        arq = dados_pracas[cod]
        tem_a = arq["analitico"] is not None
        tem_v = arq["volante"] is not None
        if tem_a and tem_v:
            pills_html.append(f'<span class="status-pill pill-ok">{cod}</span>')
        elif tem_a or tem_v:
            pills_html.append(f'<span class="status-pill pill-parcial">{cod}</span>')
        else:
            pills_html.append(f'<span class="status-pill pill-pendente">{cod}</span>')
    st.markdown("".join(pills_html), unsafe_allow_html=True)

    arq_atual = dados_pracas[praca_ativa]

    if EH_ADMIN:
        st.markdown(f"**Arquivos — {PRACAS[praca_ativa]}**")
        up_analitico = st.file_uploader(
            "Relatório Analítico",
            type=["xlsx", "xls"],
            key=f"up_analitico_{praca_ativa}",
            help="Aceita planilha1 ou relatorioanalitico (.xlsx / .xls).",
        )
        up_volante = st.file_uploader(
            "Saldo Volante",
            type=["xlsx", "xls"],
            key=f"up_volante_{praca_ativa}",
            help="Aceita planilha2 ou saldovolante (.xlsx / .xls).",
        )

        atualizou = False
        if up_analitico is not None:
            b_an = up_analitico.getvalue()
            if b_an != arq_atual["analitico"]:
                salvar_arquivo_praca(praca_ativa, "analitico", b_an, up_analitico.name)
                atualizou = True
        if up_volante is not None:
            b_vo = up_volante.getvalue()
            if b_vo != arq_atual["volante"]:
                salvar_arquivo_praca(praca_ativa, "volante", b_vo, up_volante.name)
                atualizou = True
        if atualizou:
            st.cache_data.clear()
            st.rerun()

        if arq_atual["analitico_nome"]:
            st.caption(f"Analítico: `{arq_atual['analitico_nome']}` ({arq_atual.get('analitico_atualizado', '')})")
        if arq_atual["volante_nome"]:
            st.caption(f"Volante: `{arq_atual['volante_nome']}` ({arq_atual.get('volante_atualizado', '')})")

        if arq_atual["analitico"] is not None or arq_atual["volante"] is not None:
            if st.button(f"Limpar arquivos de {praca_ativa}", use_container_width=True):
                limpar_arquivos_praca(praca_ativa)
                st.cache_data.clear()
                st.rerun()

        st.divider()
        st.markdown("**2. Base ZTEC**")
        qtd_ztec = len(st.session_state["df_ztec"])
        st.caption(f"Técnicos cadastrados: **{qtd_ztec}**")
        up_ztec = st.file_uploader(
            "Atualizar Ztec.xlsx (opcional)",
            type=["xlsx", "xls"],
            key="up_ztec",
            help="Importe uma planilha Ztec com as colunas ZTEC e NOME DO TÉCNICO no TOA.",
        )
        if up_ztec is not None:
            if st.button("Salvar ZTEC no sistema", type="primary", use_container_width=True):
                try:
                    df_novo_ztec = engine.ler_ztec_upload(up_ztec.getvalue())
                    st.session_state["df_ztec"] = df_novo_ztec
                    engine.salvar_ztec_local(df_novo_ztec)
                    st.cache_data.clear()
                    st.success(f"{len(df_novo_ztec)} técnicos salvos!")
                    st.rerun()
                except Exception as e:
                    st.error(f"Erro ao ler Ztec: {e}")

        st.divider()
        with st.expander("Ajuste fino (Fuzzy Matching)"):
            st.caption("Controle a tolerância para unificação automática de nomes parecidos.")
            th_desc = st.slider(
                "Similaridade de Materiais (%)",
                min_value=60,
                max_value=100,
                value=75,
            )
            th_tec = st.slider(
                "Similaridade de Técnicos (%)",
                min_value=70,
                max_value=100,
                value=90,
            )
    else:
        # Perfil Visualizador: apenas exibe última atualização e botão de recarregar
        if arq_atual.get("analitico_atualizado") or arq_atual.get("volante_atualizado"):
            st.caption(f"Última atualização ({praca_ativa}):")
            if arq_atual.get("analitico_atualizado"):
                st.caption(f"Analítico: {arq_atual['analitico_atualizado']}")
            if arq_atual.get("volante_atualizado"):
                st.caption(f"Volante: {arq_atual['volante_atualizado']}")
        if st.button("Atualizar dados", use_container_width=True):
            st.session_state["config"] = engine.carregar_config()
            st.session_state["df_ztec"] = engine.carregar_ztec_local()
            st.rerun()
        th_desc = 75
        th_tec = 90


# =============================================================================
# CABEÇALHO E ABAS PRINCIPAIS
# =============================================================================

st.markdown(
    f"""
    <div class="inovar-header">
        <div>
            <h1>Controle de Estoque Volante</h1>
            <p>Alterne entre Salvador, Feira de Santana e Alagoinhas na barra lateral.</p>
        </div>
        <div class="praca-badge">{PRACAS[praca_ativa]}</div>
    </div>
    """,
    unsafe_allow_html=True,
)

if EH_ADMIN:
    aba_saldo, aba_ajuste, aba_config = st.tabs(
        [
            "Pendente de Baixa",
            "Correção de Relatório Analítico",
            "Configurações",
        ]
    )
else:
    aba_saldo, aba_ajuste = st.tabs(
        [
            "Pendente de Baixa",
            "Correção de Relatório Analítico",
        ]
    )
    aba_config = None

mapa_ztec = engine.ztec_df_para_mapa(st.session_state["df_ztec"])
mapa_ztec_json = json.dumps(mapa_ztec, ensure_ascii=False, sort_keys=True)
config_json = json.dumps(st.session_state["config"], ensure_ascii=False, sort_keys=True)

bytes_analitico_atual = arq_atual["analitico"]
bytes_volante_atual = arq_atual["volante"]
arquivos_prontos = bytes_analitico_atual is not None and bytes_volante_atual is not None


# =============================================================================
# ABA 1 — PENDENTE DE BAIXA (SALDO REAL)
# =============================================================================

with aba_saldo:
    if not arquivos_prontos:
        _render_estado_vazio("o Pendente de Baixa", PRACAS[praca_ativa])
    else:
        try:
            with st.spinner(f"Calculando Saldo Real de {PRACAS[praca_ativa]}..."):
                res_sr = _rodar_saldo_real_cached(
                    bytes_analitico_atual,
                    bytes_volante_atual,
                    mapa_ztec_json,
                    config_json,
                    th_desc,
                    th_tec,
                )

            dfr = res_sr["df"]
            lims = res_sr["lims"]
            sigla_exib = praca_ativa if res_sr["sigla"] == "OUTRA" else res_sr["sigla"]

            if res_sr["ztec_faltantes"] and EH_ADMIN:
                st.warning(
                    f"**{len(res_sr['ztec_faltantes'])} código(s) ZTEC sem cadastro:** "
                    f"`{', '.join(res_sr['ztec_faltantes'])}` — cadastre-os na aba **Configurações** para atualizar automaticamente.",
                )

            qtd_neg = int((dfr["ALERTA"] == "Negativo").sum())
            qtd_lim = int((dfr["ALERTA"] == "Acima do Limite").sum())
            qtd_tecs = dfr["TÉCNICO"].nunique()

            c1, c2, c3, c4, c5 = st.columns(5)
            c1.metric("Praça", sigla_exib, help="Praça selecionada / detectada no Relatório Analítico.")
            c2.metric("Técnicos", qtd_tecs)
            c3.metric("Total de Itens", len(dfr))
            c4.metric("Saldos Negativos", qtd_neg, help="Itens onde o pendente supera o saldo volante.")
            c5.metric("Acima do Limite", qtd_lim, help="Itens com Saldo Real igual ou superior ao limite configurado.")

            st.write("")

            with st.container(border=True):
                f1, f2, f3, f4 = st.columns([2.2, 2.2, 1.5, 1.4])
                with f1:
                    tecs_sel = st.multiselect(
                        "Filtrar Técnico",
                        options=sorted(dfr["TÉCNICO"].dropna().unique()),
                        placeholder="Todos os técnicos",
                        key=f"sr_tec_{praca_ativa}",
                    )
                with f2:
                    busca_mat = st.text_input(
                        "Buscar Material ou Código",
                        placeholder="Ex: 22026265 ou CABO DROP...",
                        key=f"sr_mat_{praca_ativa}",
                    )
                with f3:
                    alerta_sel = st.selectbox(
                        "Status / Alerta",
                        options=["Todos", "Negativo", "Acima do Limite", "Normal"],
                        key=f"sr_alerta_{praca_ativa}",
                    )
                with f4:
                    st.write("")
                    st.write("")
                    excel_sr = engine.gerar_excel_saldo_real_bytes(dfr, lims)
                    st.download_button(
                        label=f"Baixar Excel ({sigla_exib})",
                        data=excel_sr,
                        file_name=f"Saldo Volante - Pendente de Baixa {sigla_exib}.xlsx",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        type="primary",
                        use_container_width=True,
                    )

            df_view = dfr.copy()
            if tecs_sel:
                df_view = df_view[df_view["TÉCNICO"].isin(tecs_sel)]
            if busca_mat.strip():
                termo = busca_mat.strip().upper()
                mask = (
                    df_view["DESCRIÇÃO"].astype(str).str.upper().str.contains(termo, na=False)
                    | df_view["CÓD. MATERIAL"].astype(str).str.upper().str.contains(termo, na=False)
                )
                df_view = df_view[mask]
            if alerta_sel != "Todos":
                df_view = df_view[df_view["ALERTA"] == alerta_sel]

            st.markdown(
                f"""
                <div class="legend-row">
                    <span>Exibindo <strong>{len(df_view)}</strong> de <strong>{len(dfr)}</strong> registros ({PRACAS[praca_ativa]})</span>
                    <span>•</span>
                    <span><span class="legend-dot" style="background:#FDF2F2; border:1px solid #B4282C;"></span>Negativo</span>
                    <span><span class="legend-dot" style="background:#FEF3C7; border:1px solid #D97706;"></span>Acima do Limite</span>
                </div>
                """,
                unsafe_allow_html=True,
            )

            st.markdown(_render_tabela_saldo_real_html(df_view, lims), unsafe_allow_html=True)

            if EH_ADMIN:
                with st.expander(
                    f"Auditoria de correções automáticas "
                    f"({len(res_sr['materiais_corrigidos'])} materiais, {len(res_sr['tecnicos_unificados'])} técnicos)"
                ):
                    if res_sr["tecnicos_unificados"]:
                        st.markdown("**Técnicos unificados por similaridade:**")
                        st.dataframe(pd.DataFrame(res_sr["tecnicos_unificados"]), use_container_width=True, hide_index=True)
                    if res_sr["materiais_corrigidos"]:
                        st.markdown("**Materiais corrigidos por similaridade:**")
                        st.dataframe(
                            pd.DataFrame(res_sr["materiais_corrigidos"]).drop_duplicates(),
                            use_container_width=True,
                            hide_index=True,
                        )
                    if not res_sr["tecnicos_unificados"] and not res_sr["materiais_corrigidos"]:
                        st.caption("Nenhuma correção fuzzy foi necessária nesta execução.")

        except Exception as e:
            st.error(f"Erro ao processar Saldo Real: {e}")


# =============================================================================
# ABA 2 — CORREÇÃO DE RELATÓRIO ANALÍTICO & PLANILHA PADRÃO
# =============================================================================

with aba_ajuste:
    if not arquivos_prontos:
        _render_estado_vazio("a Correção de Relatório Analítico", PRACAS[praca_ativa])
    else:
        try:
            with st.spinner(f"Processando ajuste sequencial de saldos ({PRACAS[praca_ativa]})..."):
                res_aj = _rodar_ajuste_cached(
                    bytes_analitico_atual,
                    bytes_volante_atual,
                    mapa_ztec_json,
                    config_json,
                )

            df_final = res_aj["df_final"]
            df_padrao = res_aj["df_padrao"]
            col_cid = res_aj["col_cidade"]
            col_tec = res_aj["col_tecnico"]

            if res_aj["ztec_faltantes"] and EH_ADMIN:
                st.warning(
                    f"**{len(res_aj['ztec_faltantes'])} código(s) ZTEC sem cadastro:** "
                    f"`{', '.join(res_aj['ztec_faltantes'])}`",
                )
            if res_aj["sem_cidade"] > 0 and EH_ADMIN:
                st.warning(f"{res_aj['sem_cidade']} linha(s) estão sem cidade preenchida.")

            total_linhas = len(df_final)
            n_ok = int((df_final["Status_Saldo"] == "OK").sum()) if total_linhas else 0
            n_ss = int((df_final["Status_Saldo"] == "Sem Saldo").sum()) if total_linhas else 0
            n_trocados = int((df_final["Ajustado"] == "Sim").sum()) if total_linhas else 0
            pct_ok = (n_ok / total_linhas * 100) if total_linhas else 0.0

            k1, k2, k3, k4, k5 = st.columns(5)
            k1.metric("Total de Lançamentos", total_linhas)
            k2.metric("Com Saldo (OK)", f"{n_ok} ({pct_ok:.1f}%)")
            k3.metric("Sem Saldo", n_ss)
            k4.metric("Códigos Substituídos", n_trocados, help="Lançamentos atendidos automaticamente por item equivalente ou mesma família.")
            k5.metric("Cidades", len(res_aj["resumo_cidades"]))

            st.write("")

            sub_lanc, sub_padrao, sub_resumo = st.tabs(
                ["Lançamentos Ajustados", "Planilha Padrão & Consolidado", "Resumo por Cidade"]
            )

            with sub_lanc:
                with st.container(border=True):
                    c_f1, c_f2, c_f3, c_f4 = st.columns(4)
                    with c_f1:
                        cidades_opts = sorted(df_final[col_cid].dropna().astype(str).unique()) if col_cid in df_final.columns else []
                        cid_sel = st.multiselect("Cidade", cidades_opts, placeholder="Todas as cidades", key=f"aj_cid_{praca_ativa}")
                    with c_f2:
                        tecs_opts = sorted(df_final[col_tec].dropna().astype(str).unique()) if col_tec in df_final.columns else []
                        tec_aj_sel = st.multiselect("Técnico", tecs_opts, placeholder="Todos os técnicos", key=f"aj_tec_{praca_ativa}")
                    with c_f3:
                        status_sel = st.selectbox("Status do Saldo", ["Todos", "OK", "Sem Saldo"], key=f"aj_st_{praca_ativa}")
                    with c_f4:
                        troca_sel = st.selectbox("Material Substituído?", ["Todos", "Sim", "Não"], key=f"aj_tr_{praca_ativa}")

                df_aj_view = df_final.copy()
                if cid_sel:
                    df_aj_view = df_aj_view[df_aj_view[col_cid].astype(str).isin(cid_sel)]
                if tec_aj_sel:
                    df_aj_view = df_aj_view[df_aj_view[col_tec].astype(str).isin(tec_aj_sel)]
                if status_sel != "Todos":
                    df_aj_view = df_aj_view[df_aj_view["Status_Saldo"] == status_sel]
                if troca_sel != "Todos":
                    df_aj_view = df_aj_view[df_aj_view["Ajustado"] == troca_sel]

                def _estilizar_ajuste(row):
                    if row["Status_Saldo"] == "Sem Saldo":
                        return ["background-color: #FDF2F2; color: #9F1D22;"] * len(row)
                    return [""] * len(row)

                st.markdown(
                    f"""
                    <div class="legend-row">
                        <span>Exibindo <strong>{len(df_aj_view)}</strong> de <strong>{len(df_final)}</strong> lançamentos ({PRACAS[praca_ativa]})</span>
                        <span>•</span>
                        <span><span class="legend-dot" style="background:#FDF2F2; border:1px solid #B4282C;"></span>Sem Saldo</span>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                # Garante índice e nomes de colunas únicos antes do Styler.apply
                df_aj_styled = df_aj_view.reset_index(drop=True).copy()
                if df_aj_styled.columns.duplicated().any():
                    novas_cols = []
                    contagem = {}
                    for col in df_aj_styled.columns:
                        c_str = str(col)
                        if c_str in contagem:
                            contagem[c_str] += 1
                            novas_cols.append(f"{c_str} ({contagem[c_str]})")
                        else:
                            contagem[c_str] = 1
                            novas_cols.append(c_str)
                    df_aj_styled.columns = novas_cols

                st.dataframe(
                    df_aj_styled.style.apply(_estilizar_ajuste, axis=1),
                    use_container_width=True,
                    height=480,
                    hide_index=True,
                )

            with sub_padrao:
                st.markdown(f"#### Lote Atual — {PRACAS[praca_ativa]} (Somente Aprovados / OK)")
                st.dataframe(df_padrao, use_container_width=True, height=300, hide_index=True)

                data_hoje = datetime.now().strftime("%d-%m-%Y")
                if EH_ADMIN:
                    b1, b2, b3 = st.columns(3)
                    with b1:
                        st.download_button(
                            f"Baixar Planilha Padrão ({praca_ativa})",
                            data=engine.gerar_excel_padrao_bytes(df_padrao),
                            file_name=f"Planilha_Padrao_{praca_ativa}_{data_hoje}.xlsx",
                            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            type="primary",
                            use_container_width=True,
                        )
                    with b2:
                        if st.button("Somar ao Consolidado do Dia", use_container_width=True):
                            st.session_state["consolidado_padrao"] = pd.concat(
                                [st.session_state["consolidado_padrao"], df_padrao],
                                ignore_index=True,
                            )
                            st.success(f"{len(df_padrao)} linhas de {praca_ativa} somadas ao consolidado!")
                    with b3:
                        if st.button("Limpar Consolidado do Dia", use_container_width=True):
                            st.session_state["consolidado_padrao"] = st.session_state["consolidado_padrao"].iloc[0:0]
                            st.info("Consolidado zerado.")

                    st.divider()
                    df_cons = st.session_state["consolidado_padrao"]
                    st.markdown(f"#### Consolidado Acumulado do Dia ({len(df_cons)} linhas)")
                    if not df_cons.empty:
                        st.dataframe(df_cons, use_container_width=True, height=260, hide_index=True)
                        st.download_button(
                            "Baixar Planilha Padrão Consolidada",
                            data=engine.gerar_excel_padrao_bytes(df_cons),
                            file_name=f"Planilha_Padrao_Consolidada_{data_hoje}.xlsx",
                            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            type="primary",
                        )
                    else:
                        st.caption("Clique em **Somar ao Consolidado do Dia** acima para acumular SSA, FSA e ALH em um único arquivo.")
                else:
                    st.download_button(
                        f"Baixar Planilha Padrão ({praca_ativa})",
                        data=engine.gerar_excel_padrao_bytes(df_padrao),
                        file_name=f"Planilha_Padrao_{praca_ativa}_{data_hoje}.xlsx",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        type="primary",
                    )

            with sub_resumo:
                if not res_aj["resumo_cidades"].empty:
                    st.dataframe(res_aj["resumo_cidades"], use_container_width=True, hide_index=True)

                    st.write("")
                    with st.container(border=True):
                        col_z1, col_z2, col_z3 = st.columns([1.4, 1.8, 1.2])
                        with col_z1:
                            st.write("")
                            st.write("")
                            st.download_button(
                                "Baixar Todas as Cidades (.ZIP)",
                                data=engine.gerar_zip_cidades_bytes(df_final, col_cid),
                                file_name=f"Ajustes_Cidades_{praca_ativa}_{datetime.now().strftime('%d-%m-%Y')}.zip",
                                mime="application/zip",
                                type="primary",
                                use_container_width=True,
                            )
                        with col_z2:
                            cidade_dl = st.selectbox(
                                "Ou selecione uma cidade específica:",
                                options=res_aj["resumo_cidades"]["Cidade"].tolist(),
                                key=f"aj_dl_cid_{praca_ativa}",
                            )
                        with col_z3:
                            st.write("")
                            st.write("")
                            df_cid_sel = df_final[df_final[col_cid].astype(str).str.strip() == cidade_dl]
                            st.download_button(
                                f"Baixar {cidade_dl}.xlsx",
                                data=engine.gerar_excel_cidade_bytes(df_cid_sel),
                                file_name=f"{cidade_dl.replace('/', '-')}_{datetime.now().strftime('%d-%m-%Y')}.xlsx",
                                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                use_container_width=True,
                            )
                else:
                    st.info("Nenhuma cidade válida encontrada no arquivo.")

        except Exception as e:
            st.error(f"Erro ao executar Ajuste de Lançamentos: {e}")


# =============================================================================
# ABA 3 — CONFIGURAÇÕES (SOMENTE ADMINISTRADOR)
# =============================================================================

if aba_config is not None:
    with aba_config:
        sub_ztec, sub_regras = st.tabs(["Cadastro ZTEC", "Limites & Equivalências"])

        with sub_ztec:
            st.caption("Edite, adicione ou remova técnicos diretamente na tabela. Clique em salvar para atualizar os cálculos.")
            df_ztec_editado = st.data_editor(
                st.session_state["df_ztec"],
                num_rows="dynamic",
                use_container_width=True,
                height=420,
                key="editor_ztec",
            )
            col_z1, _ = st.columns([1, 3])
            with col_z1:
                if st.button("Salvar Base ZTEC", type="primary", use_container_width=True):
                    st.session_state["df_ztec"] = df_ztec_editado
                    engine.salvar_ztec_local(df_ztec_editado)
                    st.cache_data.clear()
                    st.success("Base ZTEC salva! Os cálculos foram atualizados.")
                    st.rerun()

        with sub_regras:
            cfg = st.session_state["config"]

            col_r1, col_r2 = st.columns(2)
            with col_r1:
                with st.container(border=True):
                    st.markdown("**Limites de Alerta no Saldo Real**")
                    st.caption("Itens com Saldo Real maior ou igual ao limite ficam destacados em amarelo.")
                    df_lims = pd.DataFrame(
                        [{"Código": k, "Limite": v} for k, v in cfg["lims"].items()]
                    )
                    df_lims_edit = st.data_editor(df_lims, num_rows="dynamic", use_container_width=True, key="ed_lims")

            with col_r2:
                with st.container(border=True):
                    st.markdown("**Unificação de Códigos (Saldo Real)**")
                    st.caption("Converte códigos secundários para um código mestre antes do cruzamento.")
                    df_cods = pd.DataFrame(
                        [{"Código Secundário": k, "Código Mestre": v} for k, v in cfg["subs_cod"].items()]
                    )
                    df_cods_edit = st.data_editor(df_cods, num_rows="dynamic", use_container_width=True, key="ed_cods")

            with st.container(border=True):
                st.markdown("**Substituição de Nomes de Técnicos**")
                st.caption("Padroniza abreviações ou variações de nome entre o Analítico e o Volante.")
                df_subs = pd.DataFrame(
                    [{"Nome Origem": k, "Nome Padrão": v} for k, v in cfg["subs_tecnicos"].items()]
                )
                df_subs_edit = st.data_editor(df_subs, num_rows="dynamic", use_container_width=True, key="ed_subs")

            with st.container(border=True):
                st.markdown("**Regras Avançadas (Equivalências, Mesmo Item, Palavras-Chave)**")
                st.caption("Edite em JSON caso precise adicionar novos grupos equivalentes ou variantes de descrição.")
                avancado_dict = {
                    "grupos_equivalentes": cfg["grupos_equivalentes"],
                    "materiais_mesmo_item": cfg["materiais_mesmo_item"],
                    "regras_palavra_chave": cfg["regras_palavra_chave"],
                    "familias_substituicao_livre": cfg["familias_substituicao_livre"],
                }
                avancado_txt = st.text_area(
                    "Configuração Avançada (JSON)",
                    value=json.dumps(avancado_dict, ensure_ascii=False, indent=2),
                    height=260,
                    label_visibility="collapsed",
                )

            if st.button("Salvar Todas as Regras", type="primary"):
                try:
                    novo_avancado = json.loads(avancado_txt)
                    nova_cfg = {
                        "lims": {
                            str(r["Código"]).strip(): float(r["Limite"])
                            for _, r in df_lims_edit.dropna().iterrows()
                            if str(r["Código"]).strip()
                        },
                        "subs_tecnicos": {
                            str(r["Nome Origem"]).strip().upper(): str(r["Nome Padrão"]).strip().upper()
                            for _, r in df_subs_edit.dropna().iterrows()
                            if str(r["Nome Origem"]).strip()
                        },
                        "subs_cod": {
                            str(r["Código Secundário"]).strip(): str(r["Código Mestre"]).strip()
                            for _, r in df_cods_edit.dropna().iterrows()
                            if str(r["Código Secundário"]).strip()
                        },
                        **novo_avancado,
                    }
                    st.session_state["config"] = nova_cfg
                    engine.salvar_config(nova_cfg)
                    st.cache_data.clear()
                    st.success("Regras salvas com sucesso!")
                    st.rerun()
                except Exception as e:
                    st.error(f"Erro ao salvar regras (verifique o JSON): {e}")
