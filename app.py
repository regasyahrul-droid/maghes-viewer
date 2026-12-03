"""
MAGHES Viewer — Public GIS Command Center (PLN UID Jawa Tengah & DIY)
=====================================================================
Portal publik MAGHES dengan tampilan Dark Glassmorphism Premium persis MAGHES Intranet,
dilengkapi 2-Card Mode Hub, Galeri Pop-Up 13 Wilayah UP3 + 80 ULP (RBAC per unit),
Verifikasi Mandiri (Approval 1-Klik Email Tim UID), serta Rapor 4 Scorecard + Caching Cepat.
"""

import base64
import json
import math
import os

import numpy as np
import pandas as pd
import streamlit as st
from PIL import Image
from sqlalchemy import create_engine, text

from viewer_auth import authenticate, load_accounts
from viewer_remote_qa import (
    allowed_remote_schemas,
    handle_email_approval_link,
    render_remote_qa_portal,
)
from viewer_report import render_report
from viewer_monitoring import render_monthly_monitoring
from viewer_submissions import month_label, render_submission_portal, table_month
from viewer_up3_hub import (
    UP3_PROFILES,
    get_all_up3_schemas,
    get_allowed_up3_schemas,
    open_up3_selector_dialog,
    render_public_mode_hub,
    render_up3_hero_banner,
    render_up3_inline_gallery,
)

# ==========================================
# PATHS & ASSETS (Cached in Memory)
# ==========================================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOGO_PATH = os.path.join(BASE_DIR, "image", "LOGO_MAGIS.png")
LOGO_PLN_PATH = os.path.join(BASE_DIR, "image", "LOGO_PLN.png")
BG_PATH = os.path.join(BASE_DIR, "image", "BACKGROUND_MAGIS_FIX.png")


@st.cache_data(show_spinner=False)
def load_b64(path: str) -> str:
    if os.path.exists(path):
        with open(path, "rb") as f:
            return base64.b64encode(f.read()).decode()
    return ""


LOGO_B64 = load_b64(LOGO_PATH)
LOGO_PLN_B64 = load_b64(LOGO_PLN_PATH)
BG_B64 = load_b64(BG_PATH)
USERS_DB = load_accounts()


def up3_label(schema: str) -> str:
    if schema in ("all", "Semua UP3", "(Semua UP3)"):
        return "🌐 Semua UP3"
    prof = UP3_PROFILES.get(schema)
    if prof:
        return f"🏢 {prof['name']} ({prof['code']})"
    parts = str(schema).split("_")
    if len(parts) == 2 and parts[1].isdigit():
        return f"🏢 {parts[0].title()} ({parts[1]})"
    return f"🏢 {schema}"


# ==========================================
# PAGE CONFIG
# ==========================================
try:
    favicon = Image.open(LOGO_PATH)
except Exception:
    favicon = "⚡"

st.set_page_config(
    page_title="MAGHES — PLN UID Jawa Tengah GIS Command Center",
    page_icon=favicon,
    layout="wide",
    initial_sidebar_state="expanded",
)

# ==========================================
# SESSION STATE
# ==========================================
if "logged_in" not in st.session_state:
    st.session_state.update({
        "logged_in": False,
        "username": "",
        "role": "",
        "schema": "",
    })


# ==========================================
# SUPABASE ENGINE & CACHED QUERIES
# ==========================================
@st.cache_resource
def get_public_engine():
    try:
        db_url = st.secrets["SUPABASE_DB_URL"]
    except (KeyError, FileNotFoundError):
        return None
    if db_url.startswith("postgres://"):
        db_url = db_url.replace("postgres://", "postgresql+psycopg2://", 1)
    elif db_url.startswith("postgresql://"):
        db_url = db_url.replace("postgresql://", "postgresql+psycopg2://", 1)
    return create_engine(db_url, pool_pre_ping=True, pool_size=4, max_overflow=4)


@st.cache_data(ttl=45, show_spinner=False)
def load_published_list(_engine, allowed_tuple: tuple[str, ...]) -> pd.DataFrame:
    """Ambil daftar rapor terbaru (cached 45 detik) & saring tabel kotor/komparasi lama."""
    if _engine is None or not allowed_tuple:
        return pd.DataFrame()
    if len(allowed_tuple) == 1:
        df = pd.read_sql(
            text(
                "SELECT DISTINCT ON (schema_name, tabel_sumber) "
                "id, schema_name, tabel_sumber, layer_type, published_at, score_overall, total_record "
                "FROM public.tbl_published_verifications "
                "WHERE schema_name = :schema AND is_complete = true "
                "ORDER BY schema_name, tabel_sumber, published_at DESC, id DESC"
            ),
            _engine,
            params={"schema": allowed_tuple[0]},
        )
    else:
        conds = " OR ".join([f"schema_name = :s_{i}" for i in range(len(allowed_tuple))])
        params = {f"s_{i}": s for i, s in enumerate(allowed_tuple)}
        df = pd.read_sql(
            text(
                f"SELECT DISTINCT ON (schema_name, tabel_sumber) "
                f"id, schema_name, tabel_sumber, layer_type, published_at, score_overall, total_record "
                f"FROM public.tbl_published_verifications "
                f"WHERE is_complete = true AND ({conds}) "
                f"ORDER BY schema_name, tabel_sumber, published_at DESC, id DESC"
            ),
            _engine,
            params=params,
        )
    if df.empty:
        return df
    # Bersihkan tabel komparasi lama (" — ") dan tabel contoh agar daftar rapi & ringan
    mask_clean = (
        ~df["tabel_sumber"].astype(str).str.contains(" — ", regex=False, na=False)
        & ~df["tabel_sumber"].astype(str).str.upper().str.startswith("01_CONTOH")
    )
    df = df[mask_clean].copy()
    return df.sort_values(by="published_at", ascending=False).reset_index(drop=True)


@st.cache_data(ttl=120, show_spinner=False)
def load_published_report(_engine, verif_id: int, schema_name: str) -> pd.DataFrame:
    """Ambil payload rapor lengkap (cached 120 detik agar perpindahan tab instan)."""
    return pd.read_sql(
        text(
            "SELECT * FROM public.tbl_published_verifications "
            "WHERE id = :id AND schema_name = :schema AND is_complete = true"
        ),
        _engine,
        params={"id": int(verif_id), "schema": schema_name},
    )


# ==========================================
# THEME: 🛰️ GIS COMMAND CENTER (Dark Glassmorphism)
# ==========================================
def inject_css():
    st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=Inter:wght@300;400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600;700&display=swap');

:root {{
    --pln-blue: #0284C7;
    --pln-blue-light: #38BDF8;
    --pln-blue-glow: rgba(56, 189, 248, 0.28);
    --pln-green: #10B981;
    --pln-green-light: #34D399;
    --bg-base: #060D18;
    --bg-surface: rgba(13, 25, 43, 0.74);
    --bg-card: rgba(17, 32, 56, 0.68);
    --border-subtle: rgba(148, 163, 184, 0.14);
    --border-glow: rgba(56, 189, 248, 0.30);
    --text-primary: #F1F5F9;
    --text-secondary: #94A3B8;
    --text-muted: #64748B;
}}

html, body, [class*="css"] {{
    font-family: 'Plus Jakarta Sans', 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
}}

::-webkit-scrollbar {{ width: 7px; height: 7px; }}
::-webkit-scrollbar-track {{ background: rgba(6, 13, 24, 0.8); }}
::-webkit-scrollbar-thumb {{ background: rgba(56, 189, 248, 0.25); border-radius: 99px; }}
::-webkit-scrollbar-thumb:hover {{ background: rgba(56, 189, 248, 0.45); }}

.ulp-chip {{
    display: inline-block;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.66rem;
    font-weight: 600;
    color: #BAE6FD;
    background: rgba(14, 165, 233, 0.15);
    border: 1px solid rgba(56, 189, 248, 0.30);
    border-radius: 6px;
    padding: 0.14rem 0.50rem;
    margin: 2px 4px 2px 0;
    white-space: nowrap;
}}
.ulp-chip.ulp-chip-extra {{
    color: #34D399;
    background: rgba(16, 185, 129, 0.15);
    border-color: rgba(52, 211, 153, 0.32);
    font-weight: 700;
}}

.stApp {{
    background-color: var(--bg-base) !important;
    background-image:
        radial-gradient(ellipse 80% 50% at 15% -10%, rgba(14, 165, 233, 0.16), transparent 60%),
        radial-gradient(ellipse 60% 45% at 88% 5%, rgba(16, 185, 129, 0.11), transparent 55%),
        radial-gradient(ellipse 70% 50% at 50% 105%, rgba(2, 132, 199, 0.10), transparent 60%),
        linear-gradient(rgba(56, 189, 248, 0.025) 1px, transparent 1px),
        linear-gradient(90deg, rgba(56, 189, 248, 0.025) 1px, transparent 1px) !important;
    background-size: 100% 100%, 100% 100%, 100% 100%, 36px 36px, 36px 36px !important;
    background-attachment: fixed !important;
    color: var(--text-primary);
}}

[data-testid="stAppViewContainer"] {{ background-color: transparent !important; }}

.block-container {{
    padding-top: 4.4rem !important;
    padding-bottom: 3rem !important;
    max-width: 1560px !important;
}}

[data-testid="stHeader"] {{
    background: rgba(6, 13, 24, 0.82) !important;
    backdrop-filter: blur(20px) saturate(160%) !important;
    -webkit-backdrop-filter: blur(20px) saturate(160%) !important;
    border-bottom: 1px solid rgba(56, 189, 248, 0.22);
    box-shadow: 0 4px 24px rgba(0, 0, 0, 0.35);
}}
[data-testid="stHeader"]::before {{
    content: "PLN UID JAWA TENGAH  ·  GIS COMMAND CENTER";
    display: flex;
    align-items: center;
    color: #E2E8F0;
    font-size: 0.92rem;
    font-weight: 800;
    white-space: nowrap;
    padding-left: 58px;
    height: 100%;
    width: 100%;
    background-image: url("data:image/png;base64,{LOGO_PLN_B64}");
    background-size: 28px;
    background-repeat: no-repeat;
    background-position: 18px center;
    letter-spacing: 1.4px;
}}
[data-testid="stHeader"] button {{ color: var(--text-secondary) !important; }}

[data-testid="stSidebar"] {{
    background: linear-gradient(180deg, rgba(7, 15, 28, 0.94) 0%, rgba(10, 21, 38, 0.96) 100%) !important;
    backdrop-filter: blur(24px) saturate(160%) !important;
    border-right: 1px solid rgba(56, 189, 248, 0.18);
    box-shadow: 6px 0 32px rgba(0, 0, 0, 0.45);
}}
footer {{ visibility: hidden; }}

.sidebar-user-card {{
    position: relative;
    background: linear-gradient(145deg, rgba(14, 29, 52, 0.88), rgba(9, 20, 36, 0.92));
    border: 1px solid rgba(56, 189, 248, 0.25);
    border-radius: 16px;
    padding: 1.15rem 1rem;
    text-align: center;
    margin-bottom: 0.85rem;
    box-shadow: 0 8px 28px rgba(0, 0, 0, 0.35), inset 0 1px 0 rgba(255, 255, 255, 0.06);
    overflow: hidden;
}}
.sidebar-user-card::before {{
    content: "";
    position: absolute;
    top: 0; left: 0; right: 0; height: 3px;
    background: linear-gradient(90deg, #0EA5E9, #10B981, #38BDF8);
}}
.sidebar-logo {{ width: 56px; margin-bottom: 0.5rem; filter: drop-shadow(0 0 12px rgba(56, 189, 248, 0.35)); }}
.sidebar-username {{ font-weight: 800; font-size: 0.95rem; letter-spacing: 0.5px; color: #F8FAFC; }}
.sidebar-role {{
    display: inline-flex; align-items: center; gap: 6px;
    font-size: 0.66rem; font-weight: 700; text-transform: uppercase; letter-spacing: 1.1px;
    margin-top: 0.4rem; padding: 0.22rem 0.7rem; border-radius: 99px;
    background: rgba(16, 185, 129, 0.14); border: 1px solid rgba(16, 185, 129, 0.32); color: #34D399;
}}
.sidebar-divider {{ height: 1px; background: linear-gradient(90deg, transparent, rgba(56, 189, 248, 0.28), transparent); margin: 0.9rem 0; }}

[data-testid="stMetric"] {{
    position: relative;
    background: linear-gradient(145deg, rgba(15, 29, 50, 0.78), rgba(10, 20, 36, 0.85)) !important;
    backdrop-filter: blur(16px);
    border: 1px solid rgba(56, 189, 248, 0.18) !important;
    border-radius: 14px !important; padding: 1rem 1.15rem !important;
    box-shadow: 0 6px 24px rgba(0, 0, 0, 0.28) !important;
    overflow: hidden;
}}
[data-testid="stMetric"]::before {{
    content: ""; position: absolute; top: 0; left: 0; right: 0; height: 2px;
    background: linear-gradient(90deg, #0EA5E9, #10B981); opacity: 0.85;
}}
[data-testid="stMetricLabel"] {{
    font-size: 0.76rem !important; font-weight: 600 !important;
    text-transform: uppercase !important; letter-spacing: 0.6px !important; color: var(--text-secondary) !important;
}}
[data-testid="stMetricValue"] {{
    font-family: 'JetBrains Mono', monospace !important;
    font-weight: 700 !important; font-size: 1.65rem !important; color: #F8FAFC !important;
}}

[data-testid="stVerticalBlockBorderWrapper"] {{
    background: linear-gradient(145deg, rgba(14, 27, 47, 0.72), rgba(10, 20, 36, 0.80)) !important;
    backdrop-filter: blur(16px);
    border: 1px solid rgba(56, 189, 248, 0.18) !important; border-radius: 16px !important;
    box-shadow: 0 8px 26px rgba(0, 0, 0, 0.26) !important;
}}

.stButton > button, .stDownloadButton > button {{
    border-radius: 10px !important; font-weight: 600 !important; font-size: 0.84rem !important;
    transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1) !important;
    border: 1px solid rgba(148, 163, 184, 0.22) !important;
    background: rgba(17, 32, 56, 0.78) !important; color: #E2E8F0 !important;
}}
.stButton > button:hover, .stDownloadButton > button:hover {{
    border-color: rgba(56, 189, 248, 0.55) !important;
    background: rgba(22, 43, 74, 0.92) !important; color: #FFFFFF !important;
    transform: translateY(-1px); box-shadow: 0 6px 18px rgba(14, 165, 233, 0.18) !important;
}}
.stButton > button[kind="primary"], .stDownloadButton > button[kind="primary"] {{
    background: linear-gradient(135deg, #0284C7 0%, #0EA5E9 55%, #10B981 100%) !important;
    border: 1px solid rgba(56, 189, 248, 0.55) !important; color: #FFFFFF !important;
    font-weight: 700 !important; box-shadow: 0 6px 20px rgba(14, 165, 233, 0.28) !important;
}}
.stButton > button[kind="primary"]:hover, .stDownloadButton > button[kind="primary"]:hover {{
    filter: brightness(1.08); box-shadow: 0 8px 28px rgba(14, 165, 233, 0.45) !important;
}}

div[data-baseweb="select"] > div, div[data-baseweb="input"] > div, textarea {{
    background-color: rgba(10, 21, 38, 0.82) !important;
    border: 1px solid rgba(56, 189, 248, 0.20) !important;
    border-radius: 10px !important; color: var(--text-primary) !important;
}}
[data-testid="stExpander"] {{
    background: rgba(13, 25, 43, 0.65) !important;
    border: 1px solid rgba(56, 189, 248, 0.16) !important;
    border-radius: 12px !important;
}}
[data-testid="stDataFrame"] {{
    border: 1px solid rgba(56, 189, 248, 0.16) !important;
    border-radius: 12px !important; overflow: hidden;
}}

.stTabs [data-baseweb="tab-list"] {{
    gap: 6px; background: rgba(10, 20, 36, 0.78); backdrop-filter: blur(16px);
    border-radius: 14px; padding: 6px; border: 1px solid rgba(56, 189, 248, 0.20);
}}
.stTabs [data-baseweb="tab"] {{
    border-radius: 10px !important; font-weight: 600 !important; font-size: 0.84rem !important;
    padding: 0.5rem 1.05rem !important; color: var(--text-secondary) !important;
}}
.stTabs [aria-selected="true"] {{
    background: linear-gradient(135deg, rgba(2, 132, 199, 0.92), rgba(14, 165, 233, 0.85)) !important;
    color: #FFFFFF !important; box-shadow: 0 4px 16px rgba(14, 165, 233, 0.35) !important;
}}
.stTabs [data-baseweb="tab-highlight"] {{ display: none !important; }}

[data-testid="stAlert"] {{
    background: rgba(12, 24, 42, 0.82) !important;
    backdrop-filter: blur(16px) !important;
    border: 1px solid rgba(56, 189, 248, 0.22) !important;
    border-radius: 12px !important; color: var(--text-primary) !important;
}}

.header-bar {{
    position: relative;
    background: linear-gradient(135deg, rgba(12, 25, 45, 0.86) 0%, rgba(9, 19, 35, 0.92) 60%, rgba(6, 40, 48, 0.78) 100%);
    backdrop-filter: blur(20px) saturate(160%);
    border: 1px solid rgba(56, 189, 248, 0.26); border-radius: 18px;
    padding: 1.3rem 1.65rem; margin-bottom: 1.25rem;
    box-shadow: 0 12px 36px rgba(0, 0, 0, 0.35), inset 0 1px 0 rgba(255, 255, 255, 0.06);
    overflow: hidden;
}}
.header-bar::before {{
    content: ""; position: absolute; top: 0; left: 0; right: 0; height: 3px;
    background: linear-gradient(90deg, #0EA5E9, #38BDF8, #10B981);
}}
.header-bar h1 {{ font-size: 1.42rem; font-weight: 800; margin: 0; letter-spacing: -0.2px; color: #F8FAFC; }}
.header-bar p {{ font-size: 0.78rem; margin: 0.3rem 0 0; color: var(--text-secondary); font-family: 'JetBrains Mono', monospace; }}
.header-logo {{ height: 46px; margin-right: 1.1rem; vertical-align: middle; filter: drop-shadow(0 0 12px rgba(56, 189, 248, 0.35)); }}
.title-section {{ display: inline-block; vertical-align: middle; }}

.cmd-pill {{
    display: inline-flex; align-items: center; gap: 6px; padding: 0.22rem 0.68rem;
    border-radius: 99px; font-size: 0.70rem; font-weight: 700; font-family: 'JetBrains Mono', monospace;
    letter-spacing: 0.5px; background: rgba(14, 165, 233, 0.14);
    border: 1px solid rgba(56, 189, 248, 0.32); color: #38BDF8;
}}
.cmd-pill.green {{ background: rgba(16, 185, 129, 0.14); border-color: rgba(16, 185, 129, 0.35); color: #34D399; }}

[data-testid="stProgress"] > div > div > div > div {{
    background: linear-gradient(90deg, #0284C7, #38BDF8, #10B981) !important;
}}

.app-footer {{
    text-align: center; padding: 0.95rem 1.2rem; color: var(--text-muted); font-size: 0.73rem;
    border: 1px solid rgba(56, 189, 248, 0.14); margin-top: 2.5rem;
    background: rgba(8, 16, 30, 0.78); backdrop-filter: blur(14px); border-radius: 14px;
}}
.app-footer span {{ color: #38BDF8; font-weight: 600; }}
.footer-logo {{ height: 24px; vertical-align: middle; margin-right: 8px; opacity: 0.85; }}
</style>
""", unsafe_allow_html=True)


def render_footer(page: str = "validator"):
    footer_logo = f'<img class="footer-logo" src="data:image/png;base64,{LOGO_PLN_B64}">' if LOGO_PLN_B64 else ""
    if not st.session_state.get("logged_in", False) or page == "login":
        text_content = '<span>PLN UID Jawa Tengah</span> · <span>MAGHES GIS Command Center</span> · © 2026'
    else:
        text_content = (
            '<span>MAGHES Spatial QA/QC Engine</span> — Developed by <span>Rega Syahrul</span> '
            '| Contributors: <span>Dhimas Pangestu &amp; Wildan Akbar</span> · © 2026'
        )
    st.markdown(f'<div class="app-footer">{footer_logo} {text_content}</div>', unsafe_allow_html=True)


def render_card(title, score, detail=None, compact=False):
    """Dark Glassmorphism Scorecard persis MAGHES Intranet."""
    is_missing = score is None or (isinstance(score, float) and math.isnan(score))
    if is_missing:
        accent, glow, badge_bg, badge_txt = "#64748B", "rgba(100,116,139,0.20)", "rgba(100,116,139,0.16)", "DATA BELUM LENGKAP"
        display_score = "—"
        pct_bar = 0.0
        caption = detail or "Data tiga komponen belum lengkap."
    else:
        score = float(score)
        pct_bar = min(100.0, max(0.0, score))
        if score >= 95:
            accent, glow, badge_bg, badge_txt = "#34D399", "rgba(16,185,129,0.28)", "rgba(16,185,129,0.14)", "● OPTIMAL"
            display_score = ("99.9" if 99.9 < score < 100 else "100" if score == 100 else f"{score:.1f}") + "%"
        elif score >= 75:
            accent, glow, badge_bg, badge_txt = "#FBBF24", "rgba(245,158,11,0.28)", "rgba(245,158,11,0.14)", "▲ PERLU TINJAUAN"
            display_score = f"{score:.1f}%"
        else:
            accent, glow, badge_bg, badge_txt = "#F87171", "rgba(239,68,68,0.28)", "rgba(239,68,68,0.14)", "✖ KRITIS"
            display_score = f"{score:.1f}%"
        caption = detail or "Skor kesehatan hasil verifikasi QA/QC"

    pad = "0.95rem 1.05rem" if compact else "1.25rem 1.4rem"
    f_sz = "1.85rem" if compact else "2.35rem"
    mb = "14px" if compact else "20px"
    return f"""
    <div style="position:relative; padding:{pad}; border-radius:16px; background:linear-gradient(145deg, rgba(14,28,49,0.86), rgba(9,19,35,0.92)); backdrop-filter:blur(16px); border:1px solid rgba(56,189,248,0.20); box-shadow:0 8px 28px rgba(0,0,0,0.30), inset 0 1px 0 rgba(255,255,255,0.05); margin-bottom:{mb}; overflow:hidden;">
        <div style="position:absolute; top:0; left:0; right:0; height:3px; background:{accent}; box-shadow:0 0 12px {glow};"></div>
        <div style="display:flex; align-items:center; justify-content:space-between; gap:8px; margin-bottom:0.45rem;">
            <span style="font-size:0.74rem; font-weight:700; text-transform:uppercase; letter-spacing:0.7px; color:#94A3B8;">{title}</span>
            <span style="font-size:0.63rem; font-weight:700; font-family:'JetBrains Mono',monospace; padding:0.16rem 0.52rem; border-radius:99px; background:{badge_bg}; color:{accent}; border:1px solid {glow}; white-space:nowrap;">{badge_txt}</span>
        </div>
        <div style="font-family:'JetBrains Mono',monospace; font-size:{f_sz}; font-weight:800; color:{accent}; text-shadow:0 0 20px {glow}; line-height:1.15; margin:0.25rem 0 0.55rem 0;">{display_score}</div>
        <div style="width:100%; height:5px; background:rgba(148,163,184,0.14); border-radius:99px; overflow:hidden; margin-bottom:0.5rem;">
            <div style="width:{pct_bar:.1f}%; height:100%; background:linear-gradient(90deg, #0EA5E9, {accent}); border-radius:99px;"></div>
        </div>
        <div style="font-size:0.76rem; color:#CBD5E1; font-family:'Plus Jakarta Sans',sans-serif;">{caption}</div>
    </div>
    """


# ==========================================
# 1-CLICK EMAIL APPROVAL HANDLER (TIM UID)
# ==========================================
if st.query_params.get("qa_action") and st.query_params.get("job_id"):
    inject_css()
    if handle_email_approval_link(get_public_engine()):
        st.stop()


# ==========================================
# HALAMAN LOGIN (Borobudur–Wayang–Jateng HUD)
# ==========================================
if not st.session_state["logged_in"]:
    if BG_B64:
        st.markdown(f"""
        <style>
        .stApp {{
            background-image: url("data:image/png;base64,{BG_B64}");
            background-size: cover; background-position: center top;
            background-repeat: no-repeat; background-attachment: fixed;
            height: 100vh !important; overflow: hidden !important;
        }}
        .block-container {{ max-width: 100% !important; padding: 0 !important; margin: 0 !important; }}
        [data-testid="stHeader"], footer, [data-testid="stToolbar"], [data-testid="stDecoration"], [data-testid="stSidebar"] {{
            display: none !important; visibility: hidden !important;
        }}
        .magis-hud-container {{
            position: absolute; top: 1.1vh; left: 0; width: 100%;
            display: flex; flex-direction: column; align-items: center;
            z-index: 10; pointer-events: none;
        }}
        .magis-hud-row {{ display: flex; align-items: center; gap: 12px; justify-content: center; }}
        .magis-logo-hud {{ width: 46px; filter: drop-shadow(0 0 12px rgba(124, 194, 66, 0.85)); }}
        .magis-title {{
            font-size: 2.15rem; font-weight: 900; color: #7CC242;
            text-shadow: 0 0 15px rgba(124, 194, 66, 0.85);
            margin: 0; padding: 0; line-height: 1.0; letter-spacing: 1.5px;
        }}
        .magis-subtitle {{
            font-size: 0.76rem; color: #CBD5E1; letter-spacing: 0.8px; font-weight: 400;
            margin: 3px 0 0 0; text-align: center;
            text-shadow: 0 2px 8px rgba(0, 0, 0, 0.9);
        }}
        [data-testid="stForm"] {{
            background: rgba(4, 28, 44, 0.45) !important;
            backdrop-filter: blur(15px); -webkit-backdrop-filter: blur(15px);
            border: 1px solid rgba(124, 194, 66, 0.35) !important;
            border-radius: 26px !important; padding: 1.65rem 1.5rem !important;
            box-shadow: 0 0 40px rgba(0, 87, 168, 0.6) !important;
        }}
        @keyframes petirBlink {{
            0%, 100% {{ box-shadow: 0 0 6px rgba(255, 140, 0, 0.35); border-color: rgba(255, 140, 0, 0.55); color: #FFFFFF; }}
            10%, 12%, 14% {{ box-shadow: 0 0 20px rgba(255, 165, 0, 1), 0 0 36px rgba(255, 69, 0, 0.75) inset; border-color: #FF8C00; color: #FFD700; text-shadow: 0 0 10px #FF8C00; }}
            11%, 13% {{ box-shadow: none; border-color: rgba(255, 140, 0, 0.35); }}
            50% {{ box-shadow: 0 0 15px rgba(255, 140, 0, 0.6); border-color: rgba(255, 165, 0, 0.8); }}
        }}
        [data-testid="stForm"] button {{
            animation: petirBlink 3s infinite; font-weight: 700; transition: all 0.2s ease-in-out;
            background: rgba(10, 26, 46, 0.85) !important;
        }}
        [data-testid="stForm"] button:hover {{ transform: scale(1.04); box-shadow: 0 0 30px rgba(255, 165, 0, 0.9) !important; }}
        .app-footer {{
            position: fixed; bottom: 0; left: 0; width: 100%;
            margin-top: 0 !important; border: none !important;
            background: rgba(2, 16, 26, 0.85) !important;
            padding: 0.6rem !important; font-size: 0.75rem;
            text-align: center; color: #94A3B8; z-index: 999;
        }}
        .app-footer span {{ color: #38BDF8; font-weight: 600; }}
        .footer-logo {{ height: 22px; vertical-align: middle; margin-right: 8px; }}
        </style>
        <div class="magis-hud-container">
            <div class="magis-hud-row">
                <img class="magis-logo-hud" src="data:image/png;base64,{LOGO_B64}">
                <h1 class="magis-title">MAGHES</h1>
            </div>
            <p class="magis-subtitle">Monitoring, Assessment of Geodatabase Health, Evaluation &amp; Standardization</p>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("<div style='height: 41vh;'></div>", unsafe_allow_html=True)
    _, col_c, _ = st.columns([1.5, 1.0, 1.5])
    with col_c:
        with st.form("login_form"):
            st.markdown(
                "<p style='text-align:center; font-size:0.82rem; color:#A3C4DC; margin-bottom:10px;'>"
                "🔐 Login MAGHES Publik</p>",
                unsafe_allow_html=True,
            )
            u_in = st.text_input("Username", placeholder="Masukkan Username UP3 / Admin", label_visibility="collapsed")
            p_in = st.text_input("Password", type="password", placeholder="Masukkan Password", label_visibility="collapsed")
            submitted = st.form_submit_button("⚡ Masuk ke MAGHES ⚡", use_container_width=True)
            if submitted:
                account = authenticate(USERS_DB, u_in.strip(), p_in)
                if account:
                    st.session_state["logged_in"] = True
                    st.session_state["username"] = u_in.strip()
                    st.session_state["role"] = account["role"]
                    st.session_state["schema"] = account["schema"]
                    st.session_state["pub_next_view"] = "🗺️ Galeri Wilayah UP3"
                    st.rerun()
                else:
                    st.error("Username atau password tidak cocok, atau akun publik belum dikonfigurasi.")
    render_footer("login")
    st.stop()


# ==========================================
# DASHBOARD UTAMA (Sudah Login)
# ==========================================
inject_css()

db_user = st.session_state["username"]
current_role = st.session_state["role"]
user_schema = st.session_state["schema"]
engine = get_public_engine()

all_up3_schemas = get_all_up3_schemas()
allowed_up3_schemas = get_allowed_up3_schemas(current_role, user_schema)
if not allowed_up3_schemas:
    allowed_up3_schemas = [s.strip() for s in str(user_schema).split(",") if s.strip()]
remote_pilot_schemas = allowed_remote_schemas(current_role, user_schema)
has_remote_pilot = bool(remote_pilot_schemas)

# Process deferred navigation BEFORE widgets are instantiated
menu_options = ["🗺️ Galeri Wilayah UP3", "🏠 Menu UP3"]
if has_remote_pilot:
    menu_options.append("🚀 Verifikasi Mandiri")
menu_options.append("📊 Monitoring Bulanan")
if not has_remote_pilot or current_role == "admin":
    menu_options.append("📨 Ajukan Verifikasi")
menu_options.append("📋 Lihat Verifikasi")

pending_view = st.session_state.pop("pub_next_view", None)
if pending_view in menu_options:
    st.session_state["maghes_public_menu"] = pending_view
elif st.session_state.get("maghes_public_menu") not in menu_options:
    st.session_state["maghes_public_menu"] = "🗺️ Galeri Wilayah UP3"

pending_schema = st.session_state.pop("pub_next_schema", None)
if pending_schema and pending_schema in allowed_up3_schemas:
    st.session_state["pub_active_schema"] = pending_schema
if st.session_state.get("pub_active_schema") not in allowed_up3_schemas:
    st.session_state["pub_active_schema"] = allowed_up3_schemas[0] if allowed_up3_schemas else ""

active_schema = st.session_state["pub_active_schema"]

# ── SIDEBAR (Persis MAGHES Intranet) ──
with st.sidebar:
    logo_sidebar = f'<img class="sidebar-logo" src="data:image/png;base64,{LOGO_B64}">' if LOGO_B64 else ""
    role_text = "TIM EXPERTISE GIS" if current_role == "admin" else current_role.upper()
    st.markdown(f"""
    <div class="sidebar-user-card">
        {logo_sidebar}
        <div class="sidebar-username">{db_user.upper()}</div>
        <div class="sidebar-role">● {role_text}</div>
    </div>
    """, unsafe_allow_html=True)

    if st.button("🚪 Putuskan Koneksi", use_container_width=True):
        st.session_state.clear()
        st.rerun()

    st.markdown('<div class="sidebar-divider"></div>', unsafe_allow_html=True)

    menu = st.radio(
        "🧭 Menu MAGHES Publik",
        menu_options,
        key="maghes_public_menu",
    )

    st.markdown('<div class="sidebar-divider"></div>', unsafe_allow_html=True)

    selected_verif_id = None
    df_verif = pd.DataFrame()

    if menu == "📋 Lihat Verifikasi":
        if st.button("🗺️ Ganti Wilayah UP3 (Pop-Up)", type="primary", use_container_width=True, key="sb_open_up3_modal"):
            st.session_state["pub_open_up3_modal"] = True

        # Schema UP3 aktif (terkunci ke allowed_up3_schemas sesuai RBAC)
        if len(allowed_up3_schemas) > 1:
            idx_s = allowed_up3_schemas.index(active_schema) if active_schema in allowed_up3_schemas else 0
            chosen_sb_schema = st.selectbox(
                "Schema UP3 Aktif",
                allowed_up3_schemas,
                index=idx_s,
                format_func=up3_label,
                key="sb_active_schema_select",
            )
            if chosen_sb_schema != active_schema:
                st.session_state["pub_active_schema"] = chosen_sb_schema
                active_schema = chosen_sb_schema
        else:
            st.info(f"🔒 Unit Penugasan: **{up3_label(active_schema)}**")

        if engine and active_schema:
            try:
                df_all_schema = load_published_list(engine, (active_schema,))
            except Exception:
                df_all_schema = pd.DataFrame()

            if df_all_schema.empty:
                st.warning("Belum ada hasil verifikasi yang tersedia untuk UP3 ini.")
            else:
                df_verif = df_all_schema.copy()
                df_verif["bulan_data"] = df_verif["tabel_sumber"].map(table_month)
                months = sorted(df_verif["bulan_data"].dropna().unique(), reverse=True)
                if df_verif["bulan_data"].isna().any():
                    months.append("Tanpa bulan")

                selected_month = st.selectbox(
                    "Bulan Validasi",
                    months,
                    format_func=month_label,
                    key="maghes_result_month",
                )
                month_value = None if selected_month == "Tanpa bulan" else selected_month
                df_verif = df_verif[
                    df_verif["bulan_data"].isna() if month_value is None else df_verif["bulan_data"].eq(month_value)
                ].copy()

                # Sembunyikan tabel draft bertanggal (YYYYMMDD) jika tabel resmi bulanan (YYYYMM) sudah ada
                if not df_verif.empty and "tabel_sumber" in df_verif.columns and "layer_type" in df_verif.columns:
                    dated_mask = df_verif["tabel_sumber"].astype(str).str.match(r"^20\d{6}_")
                    clean_groups = set(
                        zip(
                            df_verif[~dated_mask]["schema_name"],
                            df_verif[~dated_mask]["bulan_data"],
                            df_verif[~dated_mask]["layer_type"],
                        )
                    )
                    mask_keep = ~dated_mask | ~df_verif.set_index(["schema_name", "bulan_data", "layer_type"]).index.isin(clean_groups)
                    df_verif = df_verif[mask_keep.values].copy()

                options = df_verif["id"].tolist()
                if not options:
                    st.info("Belum ada layer yang diverifikasi pada bulan ini.")
                else:
                    format_map = {
                        row["id"]: f"{row['tabel_sumber']} ({row['layer_type']})"
                        for _, row in df_verif.iterrows()
                    }
                    selected_verif_id = st.selectbox(
                        "📋 Pilih Tabel / Layer",
                        options,
                        format_func=lambda val: format_map.get(val, str(val)),
                        key="maghes_result_table",
                    )

        if st.button("🔄 Muat Ulang Data", use_container_width=True, key="sb_refresh_cache"):
            load_published_list.clear()
            load_published_report.clear()
            st.rerun()
    else:
        if current_role == "admin":
            st.info("Mode Admin UID: Akses penuh seluruh 13 wilayah UP3 Jateng.")
        else:
            st.info(f"🔒 Terkunci ke unit penugasan: **{up3_label(active_schema)}**")


# ── MAIN CONTENT AREA ──
if not engine:
    st.error("Database publik (`SUPABASE_DB_URL`) belum dikonfigurasi.")
    st.stop()

# Pop-up Galeri 13 Wilayah UP3 (jika diminta)
if st.session_state.pop("pub_open_up3_modal", False):
    open_up3_selector_dialog(
        all_up3_schemas,
        current_schema=active_schema,
        allowed_schemas=allowed_up3_schemas,
    )

# 0. LANDING PAGE: GALERI KESELURUHAN WILAYAH UP3 PLN UID JATENG (WAHH!)
if menu == "🗺️ Galeri Wilayah UP3":
    header_logo = f'<img class="header-logo" src="data:image/png;base64,{LOGO_B64}">' if LOGO_B64 else ""
    unit_pill = (
        f"{len(allowed_up3_schemas)} WILAYAH AKTIF"
        if len(allowed_up3_schemas) > 1
        else f"UNIT PENUGASAN: {UP3_PROFILES.get(active_schema, {}).get('name', active_schema.upper())}"
    )
    st.markdown(f"""
    <div class="header-bar">
        <div style="display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:0.8rem;">
            <div style="display:flex; align-items:center;">
                {header_logo}
                <div class="title-section">
                    <h1>🗺️ MAGHES — Eksplorasi Wilayah Kerja UP3 PLN UID Jawa Tengah</h1>
                    <p>PILIH KARTU WILAYAH PENUGASAN ANDA UNTUK MEMBUKA MENU ANDALAN QA/QC &amp; MONITORING</p>
                </div>
            </div>
            <div style="display:flex; gap:0.5rem; flex-wrap:wrap;">
                <span class="cmd-pill green">● PORTAL PUBLIK AKTIF</span>
                <span class="cmd-pill">{unit_pill}</span>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)
    render_up3_inline_gallery(
        all_up3_schemas,
        current_schema=active_schema,
        allowed_schemas=allowed_up3_schemas,
    )
    render_footer("validator")
    st.stop()

# 1. MENU ANDALAN UP3 (3-Card Hub setelah memilih Wilayah UP3)
if menu == "🏠 Menu UP3":
    render_public_mode_hub(LOGO_B64, allowed_up3_schemas, has_remote_pilot, active_schema=active_schema)
    if st.button("🗺️ Kembali ke Galeri Seluruh Wilayah UP3", key="hub_back_gallery"):
        st.session_state["pub_next_view"] = "🗺️ Galeri Wilayah UP3"
        st.rerun()
    render_footer("validator")
    st.stop()

# 1B. MONITORING BULANAN UPLOAD & VERIFIKASI
if menu == "📊 Monitoring Bulanan":
    render_up3_hero_banner(active_schema, LOGO_B64)
    nav1, nav2, _ = st.columns([1.3, 1.6, 3])
    with nav1:
        if st.button("🏠 Menu UP3", use_container_width=True, key="mon_nav_home"):
            st.session_state["pub_next_view"] = "🏠 Menu UP3"
            st.rerun()
    with nav2:
        if st.button("📋 Buka Rapor Verifikasi", use_container_width=True, key="mon_nav_rep"):
            st.session_state["pub_next_view"] = "📋 Lihat Verifikasi"
            st.rerun()
    render_monthly_monitoring(engine, current_role, allowed_up3_schemas)
    render_footer("validator")
    st.stop()

# 2. VERIFIKASI MANDIRI (Pilot Cilacap & Sukoharjo + Approval Email Tim UID)
if menu == "🚀 Verifikasi Mandiri":
    render_up3_hero_banner(active_schema, LOGO_B64)
    nav1, nav2, _ = st.columns([1.3, 1.6, 3])
    with nav1:
        if st.button("🏠 Menu UP3", use_container_width=True, key="rem_nav_home"):
            st.session_state["pub_next_view"] = "🏠 Menu UP3"
            st.rerun()
    with nav2:
        if st.button("📋 Buka Rapor Verifikasi", use_container_width=True, key="rem_nav_rep"):
            st.session_state["pub_next_view"] = "📋 Lihat Verifikasi"
            st.rerun()
    render_remote_qa_portal(engine, db_user, current_role, user_schema)
    render_footer("validator")
    st.stop()

# 3. AJUKAN VERIFIKASI BULANAN
if menu == "📨 Ajukan Verifikasi":
    render_up3_hero_banner(active_schema, LOGO_B64)
    nav1, nav2, _ = st.columns([1.3, 1.6, 3])
    with nav1:
        if st.button("🏠 Menu UP3", use_container_width=True, key="sub_nav_home"):
            st.session_state["pub_next_view"] = "🏠 Menu UP3"
            st.rerun()
    with nav2:
        if st.button("📋 Buka Rapor Verifikasi", use_container_width=True, key="sub_nav_rep"):
            st.session_state["pub_next_view"] = "📋 Lihat Verifikasi"
            st.rerun()
    render_submission_portal(engine, db_user, current_role, user_schema, USERS_DB.get(db_user, {}))
    render_footer("validator")
    st.stop()

# 4. LIHAT VERIFIKASI (Persis Tampilan Hasil Verifikasi MAGHES Intranet!)
render_up3_hero_banner(active_schema, LOGO_B64)

btn_c1, btn_c2, btn_c3, _ = st.columns([1.35, 1.75, 1.35, 2.2])
with btn_c1:
    if st.button("🏠 Menu Andalan UP3", use_container_width=True, key="rep_nav_home"):
        st.session_state["pub_next_view"] = "🏠 Menu UP3"
        st.rerun()
with btn_c2:
    if st.button("🗺️ Ganti Wilayah UP3 (Pop-Up)", use_container_width=True, key="rep_nav_up3"):
        st.session_state["pub_open_up3_modal"] = True
        st.rerun()
with btn_c3:
    if st.button("🔄 Refresh Rapor", use_container_width=True, key="rep_nav_refresh"):
        load_published_list.clear()
        load_published_report.clear()
        st.rerun()

if selected_verif_id is None:
    st.info("📌 Pilih tabel hasil verifikasi di sidebar kiri, atau klik **Ganti Wilayah UP3 (Pop-Up)** untuk memilih unit penugasan Anda.")
    render_up3_inline_gallery(all_up3_schemas, current_schema=active_schema, allowed_schemas=allowed_up3_schemas)
    render_footer("validator")
    st.stop()

try:
    selected_report = load_published_report(engine, int(selected_verif_id), active_schema)
except Exception:
    st.error("Laporan belum dapat dibaca. Coba klik Refresh Rapor.")
    st.stop()

if selected_report.empty:
    st.warning("Laporan tidak tersedia. Pilih kembali dari daftar hasil di sidebar.")
    st.stop()

record = selected_report.iloc[0]
pub_ts = pd.to_datetime(record["published_at"], utc=True).tz_convert("Asia/Jakarta").strftime("%d %b %Y, %H:%M WIB") if pd.notnull(record.get("published_at")) else "—"
st.success(f"✅ Menampilkan hasil verifikasi terakhir (Terakhir Publish: **{pub_ts}**)")
st.markdown(f"**Target:** `{record['schema_name']}.{record['tabel_sumber']}` | **Tipe:** **{str(record['layer_type']).upper()}**")
st.info(f"📊 **Rekapitulasi Layer:** Total Record diverifikasi: **{int(record.get('total_record') or 0):,}**")

legacy_errors = None
recap_raw = record.get("hasil_rekapitulasi")
try:
    recap = json.loads(recap_raw or "{}")
    has_snapshot = "_qa_report" in recap or "_qa_report_zlib" in recap
except (TypeError, ValueError):
    has_snapshot = False

if not has_snapshot:
    try:
        legacy_errors = pd.read_sql(
            text("SELECT * FROM public.tbl_qa_error_log_public WHERE verification_id = :vid"),
            engine,
            params={"vid": int(selected_verif_id)},
        )
    except Exception:
        st.error("Rincian log belum dapat dibaca. Coba muat ulang laporan.")

render_report(record, render_card, legacy_errors)
render_footer("validator")
