import io
import os
import json
import hashlib
import secrets
import datetime
import zipfile
import urllib.request
import urllib.parse
import urllib.error
import xml.sax.saxutils as saxutils
import pandas as pd
import yfinance as yf
import streamlit as st
import streamlit.components.v1 as components

try:
    from zoneinfo import ZoneInfo
except ImportError:
    ZoneInfo = None

st.set_page_config(
    page_title="Borsa Radar Pro",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="collapsed"
)

VARSAYILAN_ABD = [
    "NVDA", "TSLA", "AAPL", "MSFT", "AMZN", "META", "GOOGL", "AMD", "PLTR", "NFLX",
    "AVGO", "SMCI", "ARM", "INTC", "QCOM", "MU", "SOFI", "COIN", "MSTR", "MARA",
    "RIOT", "RIVN", "LCID", "NIO", "XPEV", "BABA", "PDD", "JD", "UBER", "ABNB",
    "SHOP", "SQ", "PYPL", "CRM", "SNOW", "CRWD", "PANW", "NET", "DDOG", "MDB",
    "JPM", "BAC", "GS", "MS", "V", "MA", "DIS", "BA", "XOM", "CVX"
]

VARSAYILAN_BIST = [
    "THYAO", "ASELS", "TUPRS", "GARAN", "AKBNK", "YKBNK", "ISCTR", "EREGL", "KCHOL", "SAHOL",
    "BIMAS", "MGROS", "CCOLA", "SISE", "FROTO", "TOASO", "TCELL", "TTKOM", "PETKM", "SASA",
    "HEKTS", "ASTOR", "KONTR", "EUPWR", "SMRTG", "MIATK", "REEDR", "KLKIM", "BAHKM", "OYAKC",
    "ENKAI", "EKGYO", "ALARK", "ARCLK", "VESTL", "PGSUS", "TAVHL", "KOZAL", "AEFES", "ULKER"
]

SUPABASE_URL = st.secrets.get("SUPABASE_URL", os.environ.get("SUPABASE_URL", "")).rstrip("/")
SUPABASE_KEY = st.secrets.get("SUPABASE_KEY", os.environ.get("SUPABASE_KEY", ""))

def sb_istek(method: str, endpoint: str, params: dict = None, body: dict = None):
    if not SUPABASE_URL or not SUPABASE_KEY:
        raise RuntimeError("SUPABASE_URL veya SUPABASE_KEY eksik.")
    url = f"{SUPABASE_URL}/rest/v1/{endpoint}"
    if params:
        url += "?" + urllib.parse.urlencode(params)
    headers = {
        "apikey": SUPABASE_KEY,
        "Authorization": f"Bearer {SUPABASE_KEY}",
        "Content-Type": "application/json",
        "Prefer": "return=representation"
    }
    data_bytes = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data_bytes, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            icerik = resp.read().decode("utf-8")
            return json.loads(icerik) if icerik else []
    except urllib.error.HTTPError as e:
        detay = e.read().decode("utf-8", errors="ignore")
        raise RuntimeError(f"Veritabanı Hatası ({e.code}): {detay}")

def sifre_hashle(sifre: str, salt: str = None) -> str:
    if salt is None:
        salt = secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac("sha256", sifre.encode("utf-8"), salt.encode("utf-8"), 100_000).hex()
    return f"{salt}${h}"

def sifre_dogrula(sifre: str, kayitli_hash: str) -> bool:
    try:
        salt, h = kayitli_hash.split("$", 1)
        return sifre_hashle(sifre, salt) == kayitli_hash
    except Exception:
        return False

def varsayilan_ayarlar_getir():
    return {
        "tema": "Gece",
        "aktif_pazar": "ABD",
        "aktif_sekme": "Yükselenler",
        "abd_hisseler": list(VARSAYILAN_ABD),
        "bist_hisseler": list(VARSAYILAN_BIST),
        "ozel_liste": {"ABD": [], "BIST": []},
        "grafik_secili": {"ABD": "", "BIST": ""},
        "alarm_esigi": 4.0,
        "ses_aktif": False
    }

def kullanici_ayarlarini_yukle(ayarlar: dict):
    varsayilan = varsayilan_ayarlar_getir()
    if not isinstance(ayarlar, dict):
        ayarlar = {}
    st.session_state.tema = ayarlar.get("tema", varsayilan["tema"])
    st.session_state.aktif_pazar = ayarlar.get("aktif_pazar", varsayilan["aktif_pazar"])
    st.session_state.aktif_sekme = ayarlar.get("aktif_sekme", varsayilan["aktif_sekme"])
    st.session_state.abd_hisseler = ayarlar.get("abd_hisseler", varsayilan["abd_hisseler"])
    st.session_state.bist_hisseler = ayarlar.get("bist_hisseler", varsayilan["bist_hisseler"])

    ozel = ayarlar.get("ozel_liste", {"ABD": [], "BIST": []})
    if not isinstance(ozel, dict):
        ozel = {"ABD": [], "BIST": []}
    ozel.setdefault("ABD", [])
    ozel.setdefault("BIST", [])
    st.session_state.ozel_liste = ozel

    grafik = ayarlar.get("grafik_secili", {"ABD": "", "BIST": ""})
    if not isinstance(grafik, dict):
        grafik = {"ABD": "", "BIST": ""}
    grafik.setdefault("ABD", "")
    grafik.setdefault("BIST", "")
    st.session_state.grafik_secili = grafik

    st.session_state.alarm_esigi = float(ayarlar.get("alarm_esigi", 4.0))
    st.session_state.ses_aktif = bool(ayarlar.get("ses_aktif", False))

def kullanici_ayarlarini_kaydet():
    if "kullanici" not in st.session_state or not st.session_state.kullanici:
        return
    try:
        guncel_ayarlar = {
            "tema": st.session_state.tema,
            "aktif_pazar": st.session_state.aktif_pazar,
            "aktif_sekme": st.session_state.aktif_sekme,
            "abd_hisseler": st.session_state.abd_hisseler,
            "bist_hisseler": st.session_state.bist_hisseler,
            "ozel_liste": st.session_state.ozel_liste,
            "grafik_secili": st.session_state.grafik_secili,
            "alarm_esigi": st.session_state.alarm_esigi,
            "ses_aktif": st.session_state.ses_aktif
        }
        uid = st.session_state.kullanici["id"]
        sb_istek("PATCH", "kullanicilar", params={"id": f"eq.{uid}"}, body={"ayarlar": guncel_ayarlar})
    except Exception:
        pass

if "kullanici" not in st.session_state:
    st.session_state.kullanici = None
if "uyarilan_hisseler" not in st.session_state:
    st.session_state.uyarilan_hisseler = set()

GECE_CSS = """
<style>
.stApp, [data-testid="stAppViewContainer"], [data-testid="stHeader"], section[data-testid="stSidebar"] {
    background-color: #0b0f19 !important;
    color: #f1f5f9 !important;
}
h1, h2, h3, h4, h5, h6, p, span, label, small, .stMarkdown, [data-testid="stCaptionContainer"] {
    color: #e2e8f0 !important;
}
[data-testid="stMetricValue"] { color: #38bdf8 !important; }
[data-testid="stMetricLabel"] { color: #94a3b8 !important; }
.stButton > button, .stDownloadButton > button, [data-testid="stFormSubmitButton"] > button {
    background-color: #1e293b !important;
    color: #f8fafc !important;
    border: 1px solid #475569 !important;
}
.stButton > button:hover, .stDownloadButton > button:hover, [data-testid="stFormSubmitButton"] > button:hover {
    background-color: #334155 !important;
    border-color: #38bdf8 !important;
    color: #ffffff !important;
}
.stButton > button p, .stDownloadButton > button p, .stButton > button span, .stDownloadButton > button span {
    color: #f8fafc !important;
}
div[data-baseweb="input"], div[data-baseweb="base-input"], input {
    background-color: #1e293b !important;
    color: #f8fafc !important;
    border-color: #475569 !important;
}
input::placeholder { color: #94a3b8 !important; }
[data-testid="stNumberInput"] button {
    background-color: #1e293b !important;
    color: #f8fafc !important;
    border-color: #475569 !important;
}
[data-testid="stExpander"], [data-testid="stForm"] {
    background-color: #131a2a !important;
    border: 1px solid #334155 !important;
    border-radius: 8px !important;
}
[data-testid="stExpander"] summary, [data-testid="stExpander"] summary span, [data-testid="stExpander"] summary p {
    color: #f1f5f9 !important;
}
[data-testid="stDataFrame"], [data-testid="stDataEditor"] {
    filter: invert(0.91) hue-rotate(180deg) contrast(1.05) !important;
    border-radius: 8px !important;
    overflow: hidden !important;
    border: 1px solid #475569 !important;
}
.durum-kutu {
    background-color: #132238 !important;
    color: #e0f2fe !important;
    border: 1px solid #2563eb !important;
    padding: 12px 14px !important;
    border-radius: 8px !important;
    font-size: 0.92rem !important;
    font-weight: 500 !important;
    margin-top: 4px !important;
}
</style>
"""

GUNDUZ_CSS = """
<style>
.stApp, [data-testid="stAppViewContainer"], [data-testid="stHeader"] {
    background-color: #f8fafc !important;
    color: #0f172a !important;
}
h1, h2, h3, h4, h5, h6, p, span, label, small, .stMarkdown, [data-testid="stCaptionContainer"] {
    color: #0f172a !important;
}
[data-testid="stMetricValue"] { color: #0284c7 !important; }
[data-testid="stMetricLabel"] { color: #475569 !important; }
.stButton > button, .stDownloadButton > button, [data-testid="stFormSubmitButton"] > button {
    background-color: #ffffff !important;
    color: #0f172a !important;
    border: 1px solid #cbd5e1 !important;
}
.stButton > button:hover, .stDownloadButton > button:hover, [data-testid="stFormSubmitButton"] > button:hover {
    background-color: #e2e8f0 !important;
    border-color: #0284c7 !important;
}
.stButton > button p, .stDownloadButton > button p { color: #0f172a !important; }
div[data-baseweb="input"], div[data-baseweb="base-input"], input {
    background-color: #ffffff !important;
    color: #0f172a !important;
    border-color: #cbd5e1 !important;
}
[data-testid="stExpander"], [data-testid="stForm"] {
    background-color: #ffffff !important;
    border: 1px solid #cbd5e1 !important;
    border-radius: 8px !important;
}
[data-testid="stDataFrame"], [data-testid="stDataEditor"] {
    filter: none !important;
    border-radius: 8px !important;
    border: 1px solid #cbd5e1 !important;
}
.durum-kutu {
    background-color: #e0f2fe !important;
    color: #0c4a6e !important;
    border: 1px solid #7dd3fc !important;
    padding: 12px 14px !important;
    border-radius: 8px !important;
    font-size: 0.92rem !important;
    font-weight: 500 !important;
    margin-top: 4px !important;
}
</style>
"""

def tema_css_uygula(tema):
    st.markdown(GECE_CSS if tema == "Gece" else GUNDUZ_CSS, unsafe_allow_html=True)

if not SUPABASE_URL or not SUPABASE_KEY:
    st.error("⚠️ Veritabanı bağlantı bilgileri (SUPABASE_URL ve SUPABASE_KEY) Streamlit Secrets içinde tanımlanmamış.")
    st.stop()

if st.session_state.kullanici is None:
