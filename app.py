import io
import datetime
import zipfile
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

qp = st.query_params

def qp_liste_oku(anahtar):
    val = qp.get(anahtar, "")
    if not val:
        return []
    return [x.strip().upper() for x in val.split(",") if x.strip()]

if "tema" not in st.session_state:
    st.session_state.tema = qp.get("tema", "Gece") if qp.get("tema") in ("Gece", "Gündüz") else "Gece"

if "aktif_pazar" not in st.session_state:
    st.session_state.aktif_pazar = qp.get("pazar", "ABD") if qp.get("pazar") in ("ABD", "BIST") else "ABD"

if "aktif_sekme" not in st.session_state:
    sekme_qp = qp.get("sekme", "Yükselenler")
    st.session_state.aktif_sekme = sekme_qp if sekme_qp in ("Yükselenler", "Düşenler", "Özel Liste") else "Yükselenler"
elif st.session_state.aktif_sekme not in ("Yükselenler", "Düşenler", "Özel Liste"):
    st.session_state.aktif_sekme = "Yükselenler"

if "abd_hisseler" not in st.session_state:
    st.session_state.abd_hisseler = list(VARSAYILAN_ABD)

if "bist_hisseler" not in st.session_state:
    st.session_state.bist_hisseler = list(VARSAYILAN_BIST)

if "ozel_liste" not in st.session_state or not isinstance(st.session_state.ozel_liste, dict):
    st.session_state.ozel_liste = {
        "ABD": qp_liste_oku("ozel_ABD"),
        "BIST": qp_liste_oku("ozel_BIST")
    }
else:
    st.session_state.ozel_liste.setdefault("ABD", qp_liste_oku("ozel_ABD"))
    st.session_state.ozel_liste.setdefault("BIST", qp_liste_oku("ozel_BIST"))

if "grafik_secili" not in st.session_state or not isinstance(st.session_state.grafik_secili, dict):
    st.session_state.grafik_secili = {
        "ABD": qp.get("grafik_ABD", "").strip().upper(),
        "BIST": qp.get("grafik_BIST", "").strip().upper()
    }
else:
    st.session_state.grafik_secili.setdefault("ABD", qp.get("grafik_ABD", "").strip().upper())
    st.session_state.grafik_secili.setdefault("BIST", qp.get("grafik_BIST", "").strip().upper())

if "alarm_esigi" not in st.session_state:
    st.session_state.alarm_esigi = 4.0
if "ses_aktif" not in st.session_state:
    st.session_state.ses_aktif = True
if "uyarilan_hisseler" not in st.session_state:
    st.session_state.uyarilan_hisseler = set()

# URL üzerinden gelen çift tıklama veya yıldız değişikliğini anında yakala
g_url_abd = qp.get("grafik_ABD", "").strip().upper()
if g_url_abd and g_url_abd != st.session_state.grafik_secili.get("ABD"):
    st.session_state.grafik_secili["ABD"] = g_url_abd

g_url_bist = qp.get("grafik_BIST", "").strip().upper()
if g_url_bist and g_url_bist != st.session_state.grafik_secili.get("BIST"):
    st.session_state.grafik_secili["BIST"] = g_url_bist

def duruma_gore_url_guncelle():
    try:
        st.query_params["tema"] = st.session_state.tema
        st.query_params["pazar"] = st.session_state.aktif_pazar
        st.query_params["sekme"] = st.session_state.aktif_sekme
        st.query_params["ozel_ABD"] = ",".join(st.session_state.ozel_liste.get("ABD", []))
        st.query_params["ozel_BIST"] = ",".join(st.session_state.ozel_liste.get("BIST", []))
        st.query_params["grafik_ABD"] = st.session_state.grafik_secili.get("ABD", "")
        st.query_params["grafik_BIST"] = st.session_state.grafik_secili.get("BIST", "")
    except Exception:
        pass

def tema_css_uygula(tema):
    if tema == "Gece":
        st.markdown(
            """
            <style>
            .stApp, [data-testid="stAppViewContainer"], [data-testid="stHeader"], section[data-testid="stSidebar"] {
                background-color: #0b0f19 !important;
                color: #f1f5f9 !important;
            }
            h1, h2, h3, h4, h5, h6, p, span, label, small, .stMarkdown, [data-testid="stCaptionContainer"] {
                color: #e2e8f0 !important;
            }
            [data-testid="stMetricValue"] {
                color: #38bdf8 !important;
            }
            [data-testid="stMetricLabel"] {
                color: #94a3b8 !important;
            }
            .stButton > button, .stDownloadButton > button {
                background-color: #1e293b !important;
                color: #f8fafc !important;
                border: 1px solid #475569 !important;
            }
            .stButton > button:hover, .stDownloadButton > button:hover {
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
            input::placeholder {
                color: #94a3b8 !important;
            }
            [data-testid="stNumberInput"] button {
                background-color: #1e293b !important;
                color: #f8fafc !important;
                border-color: #475569 !important;
            }
            [data-testid="stExpander"] {
                background-color: #131a2a !important;
                border: 1px solid #334155 !important;
                border-radius: 8px !important;
            }
            [data-testid="stExpander"] summary, [data-testid="stExpander"] summary span, [data-testid="stExpander"] summary p {
                color: #f1f5f9 !important;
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
            """,
            unsafe_allow_html=True
        )
    else:
        st.markdown(
            """
            <style>
            .stApp, [data-testid="stAppViewContainer"], [data-testid="stHeader"] {
                background-color: #f8fafc !important;
                color: #0f172a !important;
            }
            h1, h2, h3, h4, h5, h6, p, span, label, small, .stMarkdown, [data-testid="stCaptionContainer"] {
                color: #0f172a !important;
            }
            [data-testid="stMetricValue"] {
                color: #0284c7 !important;
            }
            [data-testid="stMetricLabel"] {
                color: #475569 !important;
            }
            .stButton > button, .stDownloadButton > button {
                background-color: #ffffff !important;
                color: #0f172a !important;
                border: 1px solid #cbd5e1 !important;
            }
            .stButton > button:hover, .stDownloadButton > button:hover {
                background-color: #e2e8f0 !important;
                border-color: #0284c7 !important;
            }
            .stButton > button p, .stDownloadButton > button p {
                color: #0f172a !important;
            }
            div[data-baseweb="input"], div[data-baseweb="base-input"], input {
                background-color: #ffffff !important;
                color: #0f172a !important;
                border-color: #cbd5e1 !important;
            }
            [data-testid="stExpander"] {
                background-color: #ffffff !important;
                border: 1px solid #cbd5e1 !important;
                border-radius: 8px !important;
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
            """,
            unsafe_allow_html=True
        )

def tarayici_sesi_cal():
    components.html(
        """
        <script>
        try {
            const ctx = new (window.AudioContext || window.webkitAudioContext)();
            [0, 0.25, 0.5].forEach(delay => {
                const osc = ctx.createOscillator();
                const gain = ctx.createGain();
                osc.type = 'sine';
                osc.frequency.setValueAtTime(1100, ctx.currentTime + delay);
                gain.gain.setValueAtTime(0.25, ctx.currentTime + delay);
                osc.connect(gain);
                gain.connect(ctx.destination);
                osc.start(ctx.currentTime + delay);
                osc.stop(ctx.currentTime + delay + 0.18);
            });
        } catch(e) {}
        </script>
        """,
        height=0,
        width=0
    )

def piyasa_durumu_getir(pazar="ABD"):
    if ZoneInfo is not None:
        try:
            ny_saat = datetime.datetime.now(ZoneInfo("America/New_York"))
            tr_saat = datetime.datetime.now(ZoneInfo("Europe/Istanbul"))
        except Exception:
            utc_simdi = datetime.datetime.now(datetime.timezone.utc)
            ny_saat = utc_simdi - datetime.timedelta(hours=5)
            tr_saat = utc_simdi + datetime.timedelta(hours=3)
    else:
        utc_simdi = datetime.datetime.now(datetime.timezone.utc)
        ny_saat = utc_simdi - datetime.timedelta(hours=5)
        tr_saat = utc_simdi + datetime.timedelta(hours=3)

    if pazar == "BIST":
        if tr_saat.weekday() >= 5:
            return tr_saat, ny_saat, "BIST: HAFTA SONU (Kapalı)"
        t_0940 = tr_saat.replace(hour=9, minute=40, second=0, microsecond=0)
        t_0955 = tr_saat.replace(hour=9, minute=55, second=0, microsecond=0)
        t_1000 = tr_saat.replace(hour=10, minute=0, second=0, microsecond=0)
        t_1800 = tr_saat.replace(hour=18, minute=0, second=0, microsecond=0)
        t_1805 = tr_saat.replace(hour=18, minute=5, second=0, microsecond=0)
        t_1810 = tr_saat.replace(hour=18, minute=10, second=0, microsecond=0)

        if tr_saat < t_0940:
            kalan = int((t_0940 - tr_saat).total_seconds() // 60)
            return tr_saat, ny_saat, f"BIST SEANS ÖNCESİ (Emir Toplamaya {kalan} dk)"
        elif t_0940 <= tr_saat < t_0955:
            kalan_sn = int((t_0955 - tr_saat).total_seconds())
            dk, sn = divmod(kalan_sn, 60)
            return tr_saat, ny_saat, f"BIST EMİR TOPLAMA (09:55 Eşleşmeye {dk}d {sn}s)"
        elif t_0955 <= tr_saat < t_1000:
            kalan_sn = int((t_1000 - tr_saat).total_seconds())
            dk, sn = divmod(kalan_sn, 60)
            return tr_saat, ny_saat, f"BIST AÇILIŞ EŞLEŞMESİ! (Sürekli İşlem: {dk}d {sn}s)"
        elif t_1000 <= tr_saat < t_1800:
            return tr_saat, ny_saat, "BIST: SÜREKLİ İŞLEM SEANSI AÇIK (Canlı)"
        elif t_1800 <= tr_saat < t_1805:
            kalan_sn = int((t_1805 - tr_saat).total_seconds())
            dk, sn = divmod(kalan_sn, 60)
            return tr_saat, ny_saat, f"BIST KAPANIŞ EMİR TOPLAMA (18:05 Eşleşmeye {dk}d {sn}s)"
        elif t_1805 <= tr_saat <= t_1810:
            return tr_saat, ny_saat, "BIST KAPANIŞ EŞLEŞMESİ (Son Fiyat İşlem)"
        else:
            return tr_saat, ny_saat, "BIST: SEANS KAPALI"
    else:
        if ny_saat.weekday() >= 5:
            return tr_saat, ny_saat, "ABD: HAFTA SONU (Kapalı)"
        acilis = ny_saat.replace(hour=9, minute=30, second=0, microsecond=0)
        kapanis = ny_saat.replace(hour=16, minute=0, second=0, microsecond=0)
        if ny_saat < acilis:
            kalan_sn = (acilis - ny_saat).total_seconds()
            kalan_dk = int(kalan_sn // 60)
            kalan_s = int(kalan_sn % 60)
            durum = f"ABD KRİTİK SON 10 DK! ({kalan_dk}d {kalan_s}s)" if kalan_dk <= 10 else f"ABD PRE-MARKET AKTİF ({kalan_dk}d {kalan_s}s)"
            return tr_saat, ny_saat, durum
        elif acilis <= ny_saat <= kapanis:
            return tr_saat, ny_saat, "ABD: RESMİ SEANS AÇIK (Canlı)"
        else:
            return tr_saat, ny_saat, "ABD: AFTER-HOURS (Borsa Dışı Takip)"

def rsi_hesapla(seri, periyot=14):
    if len(seri) < periyot + 1:
        return None
    s = pd.Series(seri, dtype=float)
    fark = s.diff()
    kazanc = fark.clip(lower=0)
    kayip = -fark.clip(upper=0)
    ort_kazanc = kazanc.ewm(alpha=1/periyot, min_periods=periyot, adjust=False).mean()
    ort_kayip = kayip.ewm(alpha=1/periyot, min_periods=periyot, adjust=False).mean()
    son_kayip = ort_kayip.iloc[-1]
    if son_kayip == 0:
        return 100.0
    rs = ort_kazanc.iloc[-1] / son_kayip
    return round(float(100 - (100 / (1 + rs))), 1)

@st.cache_data(ttl=20)
def dolar_tl_cek():
    try:
        df = yf.download("USDTRY=X", period="2d", interval="15m", progress=False)
        if not df.empty:
            son = df["Close"].dropna().iloc[-1]
            if hasattr(son, "iloc"):
                son = son.iloc[0]
            return round(float(son), 4)
    except Exception:
        pass
    return None

@st.cache_data(ttl=20)
def tum_hisseleri_tara(hisse_tuple, pazar, alarm_esigi):
    if not hisse_tuple:
        return [], []
    semboller = [f"{s}.IS" if (pazar == "BIST" and not s.endswith(".IS")) else s for s in hisse_tuple]
    prepost = False if pazar == "BIST" else True

    try:
        gunluk = yf.download(semboller, period="3mo", interval="1d", group_by="ticker", progress=False, threads=True)
        seans_ici = yf.download(semboller, period="1d", interval="5m", prepost=prepost, group_by="ticker", progress=False, threads=True)
    except Exception:
        return [], []

    sonuclar = []
    tek_hisse = (len(semboller) == 1)

    for orijinal, y_sembol in zip(hisse_tuple, semboller):
        try:
            df_g = gunluk if tek_hisse else gunluk[y_sembol]
            df_s = seans_ici if tek_hisse else seans_ici[y_sembol]

            g_closes = df_g["Close"].dropna()
            if len(g_closes) < 1:
                continue

            s_closes = df_s["Close"].dropna() if not df_s.empty else pd.Series(dtype=float)

            if not s_closes.empty:
                son_fiyat = float(s_closes.iloc[-1])
                seri = [round(float(x), 2) for x in s_closes.tail(70).tolist()]
                gun_yuksek = float(df_s["High"].dropna().max()) if not df_s["High"].dropna().empty else son_fiyat
                gun_dusuk = float(df_s["Low"].dropna().min()) if not df_s["Low"].dropna().empty else son_fiyat
                toplam_hacim = int(df_s["Volume"].dropna().sum()) if not df_s["Volume"].dropna().empty else 0
                son_tarih = s_closes.index[-1].date()
                onceki_gunler = g_closes[g_closes.index.date < son_tarih]
                onceki = float(onceki_gunler.iloc[-1]) if not onceki_gunler.empty else float(g_closes.iloc[-2] if len(g_closes) >= 2 else g_closes.iloc[-1])
            else:
                son_fiyat = float(g_closes.iloc[-1])
                onceki = float(g_closes.iloc[-2]) if len(g_closes) >= 2 else son_fiyat
                seri = [round(float(x), 2) for x in g_closes.tail(30).tolist()]
                gun_yuksek = float(df_g["High"].dropna().iloc[-1])
                gun_dusuk = float(df_g["Low"].dropna().iloc[-1])
                toplam_hacim = int(df_g["Volume"].dropna().iloc[-1])

            if onceki == 0:
                continue

            gunluk_liste = [float(x) for x in g_closes.tolist()]
            if not s_closes.empty:
                gunluk_liste.append(son_fiyat)

            rsi_deger = rsi_hesapla(gunluk_liste, 14)
            ma20 = round(float(pd.Series(gunluk_liste).tail(20).mean()), 2) if len(gunluk_liste) >= 5 else round(son_fiyat, 2)
            ma50 = round(float(pd.Series(gunluk_liste).tail(50).mean()), 2) if len(gunluk_liste) >= 20 else ma20
            ma20_seri = [round(float(x), 2) for x in pd.Series(seri).rolling(window=min(10, max(2, len(seri)//3)), min_periods=1).mean().tolist()]

            fark_yuzde = ((son_fiyat - onceki) / onceki) * 100
            tavan_fiyat = round(onceki * 1.10, 2) if pazar == "BIST" else None
            taban_fiyat = round(onceki * 0.90, 2) if pazar == "BIST" else None

            if pazar == "BIST":
                if fark_yuzde >= 9.85:
                    yon = f"TAVAN! ({tavan_fiyat:.2f})"
                elif fark_yuzde >= 8.50:
                    yon = f"TAVANA YAKIN ({tavan_fiyat:.2f})"
                elif fark_yuzde <= -9.85:
                    yon = f"TABAN! ({taban_fiyat:.2f})"
                elif fark_yuzde <= -8.50:
                    yon = f"TABANA YAKIN ({taban_fiyat:.2f})"
                elif fark_yuzde >= alarm_esigi:
                    yon = f"GÜÇLÜ YÜKSELİŞ (+%{alarm_esigi:.1f}!)"
                elif fark_yuzde >= 1.5:
                    yon = "Yukarı"
                elif fark_yuzde <= -alarm_esigi:
                    yon = f"SERT DÜŞÜŞ (-%{alarm_esigi:.1f})"
                elif fark_yuzde <= -1.5:
                    yon = "Aşağı"
                else:
                    yon = "Yatay / Nötr"
            else:
                if fark_yuzde >= alarm_esigi:
                    yon = f"GÜÇLÜ GAP-UP (+%{alarm_esigi:.1f}!)"
                elif fark_yuzde >= 1.5:
                    yon = "Yukarı (Gap-Up)"
                elif fark_yuzde <= -alarm_esigi:
                    yon = f"SERT GAP-DOWN (-%{alarm_esigi:.1f})"
                elif fark_yuzde <= -1.5:
                    yon = "Aşağı (Gap-Down)"
                else:
                    yon = "Yatay / Nötr"

            sonuclar.append({
                "Hisse": orijinal,
                "Onceki": round(onceki, 2),
                "Anlik": round(son_fiyat, 2),
                "Yuksek": round(gun_yuksek, 2),
                "Dusuk": round(gun_dusuk, 2),
                "Tavan": tavan_fiyat,
                "Taban": taban_fiyat,
                "Degisim": round(float(fark_yuzde), 2),
                "RSI": rsi_deger if rsi_deger is not None else 50.0,
                "MA20": ma20,
                "MA50": ma50,
                "Hacim": toplam_hacim,
                "Yon": yon,
                "Seri": seri,
                "MA20_Seri": ma20_seri
            })
        except Exception:
            continue

    yukselenler = sorted([x for x in sonuclar if x["Degisim"] >= 0], key=lambda x: x["Degisim"], reverse=True)
    dusenler = sorted([x for x in sonuclar if x["Degisim"] < 0], key=lambda x: x["Degisim"])
    return yukselenler, dusenler

def excel_sayfa_xml(kayitlar):
    basliklar = ["Hisse", "Onceki Kapanis", "Anlik Fiyat", "Gun Yuksek", "Gun Dusuk", "Degisim %", "RSI(14)", "MA20", "Hacim", "Durum / Yon"]
    rows_xml = []
    header_cells = "".join(
        f'<c r="{chr(65+i)}1" s="1" t="inlineStr"><is><t>{saxutils.escape(h)}</t></is></c>'
        for i, h in enumerate(basliklar)
    )
    rows_xml.append(f'<row r="1" ht="22" customHeight="1">{header_cells}</row>')

    for idx, item in enumerate(kayitlar, start=2):
        deg_style = "3" if item["Degisim"] >= 0 else "4"
        row_cells = (
            f'<c r="A{idx}" s="6" t="inlineStr"><is><t>{saxutils.escape(item["Hisse"])}</t></is></c>'
            f'<c r="B{idx}" s="2"><v>{item["Onceki"]}</v></c>'
            f'<c r="C{idx}" s="2"><v>{item["Anlik"]}</v></c>'
            f'<c r="D{idx}" s="2"><v>{item["Yuksek"]}</v></c>'
            f'<c r="E{idx}" s="2"><v>{item["Dusuk"]}</v></c>'
            f'<c r="F{idx}" s="{deg_style}"><v>{item["Degisim"]}</v></c>'
            f'<c r="G{idx}" s="0"><v>{item.get("RSI", 50.0)}</v></c>'
            f'<c r="H{idx}" s="2"><v>{item.get("MA20", item["Anlik"])}</v></c>'
            f'<c r="I{idx}" s="5"><v>{item["Hacim"]}</v></c>'
            f'<c r="J{idx}" s="0" t="inlineStr"><is><t>{saxutils.escape(item["Yon"])}</t></is></c>'
        )
        rows_xml.append(f'<row r="{idx}">{row_cells}</row>')

    son_satir = max(2, len(kayitlar) + 1)
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f'<sheetData>{"".join(rows_xml)}</sheetData>'
        f'<autoFilter ref="A1:J{son_satir}"/>'
        '</worksheet>'
    )

def excel_bayt_olustur(yukselenler, dusenler, pazar="ABD"):
    para_kodu = "$#,##0.00" if pazar == "ABD" else "[$TL-tr-TR] #,##0.00"
    content_types = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/worksheets/sheet2.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>'
    rels = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>'
    wb_rels = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet2.xml"/><Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>'
    workbook = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Yukselenler" sheetId="1" r:id="rId1"/><sheet name="Dusenler" sheetId="2" r:id="rId2"/></sheets></workbook>'
    styles = f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><numFmts count="3"><numFmt numFmtId="164" formatCode="{para_kodu}"/><numFmt numFmtId="165" formatCode="+0.00&quot;%&quot;;-0.00&quot;%&quot;;0.00&quot;%&quot;"/><numFmt numFmtId="166" formatCode="#,##0"/></numFmts><fonts count="4"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font><font><b/><sz val="11"/><color rgb="FF007A33"/><name val="Calibri"/></font><font><b/><sz val="11"/><color rgb="FFC00000"/><name val="Calibri"/></font></fonts><fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FF1F4E78"/></patternFill></fill></fills><borders count="2"><border><left/><right/><top/><bottom/><diagonal/></border><border><left style="thin"><color rgb="FFD9D9D9"/></left><right style="thin"><color rgb="FFD9D9D9"/></right><top style="thin"><color rgb="FFD9D9D9"/></top><bottom style="thin"><color rgb="FFD9D9D9"/></bottom></border></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs><cellXfs count="7"><xf numFmtId="0" fontId="0" fillId="0" borderId="1" applyBorder="1"/><xf numFmtId="0" fontId="1" fillId="2" borderId="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center"/></xf><xf numFmtId="164" fontId="0" fillId="0" borderId="1" applyNumberFormat="1" applyBorder="1"/><xf numFmtId="165" fontId="2" fillId="0" borderId="1" applyNumberFormat="1" applyFont="1" applyBorder="1"/><xf numFmtId="165" fontId="3" fillId="0" borderId="1" applyNumberFormat="1" applyFont="1" applyBorder="1"/><xf numFmtId="166" fontId="0" fillId="0" borderId="1" applyNumberFormat="1" applyBorder="1"/><xf numFmtId="0" fontId="0" fillId="0" borderId="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center"/></xf></cellXfs></styleSheet>'

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("xl/_rels/workbook.xml.rels", wb_rels)
        zf.writestr("xl/workbook.xml", workbook)
        zf.writestr("xl/styles.xml", styles)
        zf.writestr("xl/worksheets/sheet1.xml", excel_sayfa_xml(yukselenler))
        zf.writestr("xl/worksheets/sheet2.xml", excel_sayfa_xml(dusenler))
    return buf.getvalue()

def grafik_ciz_vegalite(seri, ma_seri, tema):
    gece = (tema == "Gece")
    bg_renk = "#131a2a" if gece else "#ffffff"
    grid_renk = "#263248" if gece else "#e2e8f0"
    etiket_renk = "#cbd5e1" if gece else "#334155"

    kayitlar = []
    for i, (f, m) in enumerate(zip(seri, ma_seri)):
        kayitlar.append({"Zaman": i + 1, "Deger": f, "Seri": "Fiyat"})
        kayitlar.append({"Zaman": i + 1, "Deger": m, "Seri": "MA20"})

    spec = {
        "background": bg_renk,
        "height": 230,
        "data": {"values": kayitlar},
        "mark": {"type": "line", "strokeWidth": 2.4, "point": False},
        "encoding": {
            "x": {
                "field": "Zaman",
                "type": "quantitative",
                "title": None,
                "axis": {"gridColor": grid_renk, "labelColor": etiket_renk, "tickColor": grid_renk, "domainColor": grid_renk}
            },
            "y": {
                "field": "Deger",
                "type": "quantitative",
                "scale": {"zero": False},
                "title": None,
                "axis": {"gridColor": grid_renk, "labelColor": etiket_renk, "tickColor": grid_renk, "domainColor": grid_renk}
            },
            "color": {
                "field": "Seri",
                "type": "nominal",
                "scale": {"domain": ["Fiyat", "MA20"], "range": ["#38bdf8", "#f59e0b"]},
                "legend": {"orient": "bottom", "title": None, "labelColor": etiket_renk}
            }
        },
        "config": {"view": {"stroke": grid_renk}}
    }
    st.vega_lite_chart(spec, use_container_width=True)

def html_interaktif_tablo(kayit_listesi, pazar, aktif_kod, tema):
    if not kayit_listesi:
        st.write("Bu listede hisse bulunamadı.")
        return

    gece = (tema == "Gece")
    ozel_kume = set(st.session_state.ozel_liste.get(pazar, []))

    bg = "#111827" if gece else "#ffffff"
    th_bg = "#1e293b" if gece else "#f1f5f9"
    border = "#334155" if gece else "#cbd5e1"
    text_main = "#f1f5f9" if gece else "#0f172a"
    text_sub = "#94a3b8" if gece else "#475569"
    row_hover = "#1e293b" if gece else "#f8fafc"
    row_active = "#172554" if gece else "#e0f2fe"

    satirlar_html = []
    for item in kayit_listesi:
        h = item["Hisse"]
        yildizli = h in ozel_kume
        yildiz_ikon = "⭐" if yildizli else "☆"
        yildiz_renk = "#facc15" if yildizli else text_sub
        deg = item["Degisim"]
        deg_renk = "#22c55e" if deg >= 0 else "#ef4444"
        deg_str = f"{deg:+.2f}%"
        aktif_cls = "aktif-satir" if h == aktif_kod else ""

        satirlar_html.append(
            f'<tr class="hisse-satir {aktif_cls}" data-kod="{h}" ondblclick="grafikAc(\'{h}\')" title="Grafiği açmak için çift tıklayın">'
            f'<td class="yildiz-hucre" onclick="event.stopPropagation(); yildizDegistir(\'{h}\')" style="color:{yildiz_renk};">{yildiz_ikon}</td>'
            f'<td class="kod-hucre">{h}</td>'
            f'<td>{item["Anlik"]:.2f}</td>'
            f'<td style="color:{deg_renk}; font-weight:700;">{deg_str}</td>'
            f'<td>{item.get("RSI", 50.0):.1f}</td>'
            f'<td>{item.get("MA20", item["Anlik"]):.2f}</td>'
            f'<td>{item["Onceki"]:.2f}</td>'
            f'<td>{item["Yuksek"]:.2f}</td>'
            f'<td>{item["Dusuk"]:.2f}</td>'
            f'<td>{item["Hacim"]:,}</td>'
            f'<td class="yon-hucre">{saxutils.escape(item["Yon"])}</td>'
            f'</tr>'
        )

    yukseklik = min(460, max(120, 44 + len(kayit_listesi) * 36))

    tablo_html = f"""
    <!DOCTYPE html>
    <html>
    <head>
    <meta charset="utf-8">
    <style>
        * {{ box-sizing: border-box; margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }}
        body {{ background: transparent; color: {text_main}; }}
        .tablo-kapsayici {{
            width: 100%;
            max-height: {yukseklik}px;
            overflow: auto;
            background: {bg};
            border: 1px solid {border};
            border-radius: 8px;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            font-size: 13px;
            white-space: nowrap;
        }}
        thead th {{
            position: sticky;
            top: 0;
            background: {th_bg};
            color: {text_sub};
            font-weight: 600;
            text-align: right;
            padding: 9px 10px;
            border-bottom: 1px solid {border};
            z-index: 2;
        }}
        thead th:nth-child(1) {{ text-align: center; width: 42px; }}
        thead th:nth-child(2) {{ text-align: left; }}
        thead th:nth-child(11) {{ text-align: left; }}
        tbody tr {{
            border-bottom: 1px solid {border};
            cursor: pointer;
            user-select: none;
            transition: background 0.12s;
        }}
        tbody tr:hover {{ background: {row_hover}; }}
        tbody tr.aktif-satir {{ background: {row_active}; }}
        td {{
            padding: 8px 10px;
            text-align: right;
            color: {text_main};
        }}
        td.yildiz-hucre {{
            text-align: center;
            font-size: 17px;
            cursor: pointer;
        }}
        td.yildiz-hucre:hover {{ transform: scale(1.2); }}
        td.kod-hucre {{
            text-align: left;
            font-weight: 700;
            color: #38bdf8;
        }}
        td.yon-hucre {{
            text-align: left;
            color: {text_sub};
        }}
    </style>
    </head>
    <body>
    <div class="tablo-kapsayici">
        <table>
            <thead>
                <tr>
                    <th>⭐</th>
                    <th>Hisse</th>
                    <th>Anlık</th>
                    <th>Değişim %</th>
                    <th>RSI(14)</th>
                    <th>MA20</th>
                    <th>Önceki</th>
                    <th>Yüksek</th>
                    <th>Düşük</th>
                    <th>Hacim</th>
                    <th>Durum / Yön</th>
                </tr>
            </thead>
            <tbody>
                {"".join(satirlar_html)}
            </tbody>
        </table>
    </div>
    <script>
        const pazar = "{pazar}";

        function grafikAc(kod) {{
            try {{
                const url = new URL(window.parent.location.href);
                url.searchParams.set("grafik_" + pazar, kod);
                window.parent.location.href = url.toString();
            }} catch(e) {{
                const url = new URL(window.top.location.href);
                url.searchParams.set("grafik_" + pazar, kod);
                window.top.location.href = url.toString();
            }}
        }}

        function yildizDegistir(kod) {{
            try {{
                const targetWin = window.parent || window.top;
                const url = new URL(targetWin.location.href);
                const paramAdi = "ozel_" + pazar;
                const mevcut = (url.searchParams.get(paramAdi) || "").split(",").filter(Boolean);
                const idx = mevcut.indexOf(kod);
                if (idx >= 0) {{
                    mevcut.splice(idx, 1);
                }} else {{
                    mevcut.push(kod);
                }}
                url.searchParams.set(paramAdi, mevcut.join(","));
                targetWin.location.href = url.toString();
            }} catch(e) {{}}
        }}

        // Mobil cihazlarda çift dokunma desteği
        let sonDokunmaZaman = 0;
        let sonDokunmaKod = "";
        document.querySelectorAll("tr.hisse-satir").forEach(tr => {{
            tr.addEventListener("touchend", function(e) {{
                if (e.target.classList.contains("yildiz-hucre")) return;
                const simdi = Date.now();
                const kod = this.getAttribute("data-kod");
                if (kod === sonDokunmaKod && (simdi - sonDokunmaZaman) < 400) {{
                    grafikAc(kod);
                }}
                sonDokunmaZaman = simdi;
                sonDokunmaKod = kod;
            }});
        }});
    </script>
    </body>
    </html>
    """
    components.html(tablo_html, height=yukseklik + 6, scrolling=False)

# --- ÜST BAŞLIK, TEMA & EXCEL ---
col_baslik, col_tema, col_excel = st.columns([2.2, 1.3, 1.1])
with col_baslik:
    st.title("📈 Borsa Radar Pro")

with col_tema:
    tema_secim = st.radio(
        "Tema",
        ["Gece", "Gündüz"],
        index=0 if st.session_state.tema == "Gece" else 1,
        format_func=lambda x: "🌙 Gece" if x == "Gece" else "☀️ Gündüz",
        horizontal=True,
        label_visibility="collapsed"
    )
    if tema_secim != st.session_state.tema:
        st.session_state.tema = tema_secim
        duruma_gore_url_guncelle()
        st.rerun()

with col_excel:
    pazar_aktif_bas = st.session_state.aktif_pazar
    liste_bas = tuple(st.session_state["abd_hisseler"] if pazar_aktif_bas == "ABD" else st.session_state["bist_hisseler"])
    yuk_bas, dus_bas = tum_hisseleri_tara(liste_bas, pazar_aktif_bas, st.session_state.alarm_esigi)
    if yuk_bas or dus_bas:
        zaman_bas = datetime.datetime.now().strftime("%Y%m%d_%H%M")
        excel_data_bas = excel_bayt_olustur(yuk_bas, dus_bas, pazar_aktif_bas)
        st.download_button(
            label="📥 Excel",
            data=excel_data_bas,
            file_name=f"{pazar_aktif_bas}_Radar_{zaman_bas}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True
        )

tema_css_uygula(st.session_state.tema)

# --- KONTROL PANELİ ---
col_p1, col_p2, col_p3 = st.columns([1.1, 1.3, 1.6])
with col_p1:
    pazar_secim = st.radio(
        "Pazar Seçimi",
        ["ABD", "BIST"],
        index=0 if st.session_state.aktif_pazar == "ABD" else 1,
        horizontal=True,
        label_visibility="collapsed"
    )
    if pazar_secim != st.session_state.aktif_pazar:
        st.session_state.aktif_pazar = pazar_secim
        duruma_gore_url_guncelle()
        st.rerun()

with col_p2:
    otomatik_yenile = st.toggle("Canlı Yenile (20s)", value=True)
    st.session_state.ses_aktif = st.toggle("Sesli Alarm", value=st.session_state.ses_aktif)

with col_p3:
    yeni_esik = st.number_input("Alarm Eşiği (%)", min_value=0.5, max_value=20.0, value=st.session_state.alarm_esigi, step=0.5)
    if yeni_esik != st.session_state.alarm_esigi:
        st.session_state.alarm_esigi = yeni_esik
        st.session_state.uyarilan_hisseler.clear()

# --- HİSSE EKLE / ÇIKAR ---
with st.expander("➕ Hisse Ekle / Çıkar & ⭐ Özel Liste Yönetimi"):
    c_ekle1, c_ekle2, c_ekle3 = st.columns([2, 1, 1])
    anahtar = "abd_hisseler" if pazar_secim == "ABD" else "bist_hisseler"
    with c_ekle1:
        girilen_kod = st.text_input("Hisse Kodu", placeholder="Örn: THYAO veya NVDA", label_visibility="collapsed").strip().upper().replace(".IS", "")
    with c_ekle2:
        if st.button("Ekle", use_container_width=True) and girilen_kod:
            if girilen_kod not in st.session_state[anahtar]:
                st.session_state[anahtar].insert(0, girilen_kod)
                st.rerun()
    with c_ekle3:
        if st.button("Çıkar", use_container_width=True) and girilen_kod:
            if girilen_kod in st.session_state[anahtar]:
                st.session_state[anahtar].remove(girilen_kod)
            if girilen_kod in st.session_state.ozel_liste.get(pazar_secim, []):
                st.session_state.ozel_liste[pazar_secim].remove(girilen_kod)
                duruma_gore_url_guncelle()
            st.rerun()

    st.caption(f"Mevcut Özel Liste ({pazar_secim}): " + (", ".join(st.session_state.ozel_liste.get(pazar_secim, [])) or "Henüz hisse işaretlenmedi"))

# --- CANLI AKIŞ BÖLÜMÜ ---
run_every = 20 if otomatik_yenile else None

@st.fragment(run_every=run_every)
def canli_panel():
    pazar = st.session_state.aktif_pazar
    esik = st.session_state.alarm_esigi
    liste = tuple(st.session_state["abd_hisseler"] if pazar == "ABD" else st.session_state["bist_hisseler"])

    tr_saat, ny_saat, durum_metni = piyasa_durumu_getir(pazar)
    kur = dolar_tl_cek()

    m1, m2, m3 = st.columns(3)
    m1.metric("USD / TRY", f"{kur:.4f} ₺" if kur else "--.--")
    m2.metric("TR / NY Saat", f"{tr_saat.strftime('%H:%M')} | {ny_saat.strftime('%H:%M')}")
    m3.markdown(f'<div class="durum-kutu">{durum_metni}</div>', unsafe_allow_html=True)

    yukselenler, dusenler = tum_hisseleri_tara(liste, pazar, esik)

    yeni_alarmlar = []
    for item in yukselenler:
        anahtar_alarm = f"{pazar}:{item['Hisse']}"
        if item["Degisim"] >= esik and anahtar_alarm not in st.session_state.uyarilan_hisseler:
            st.session_state.uyarilan_hisseler.add(anahtar_alarm)
            yeni_alarmlar.append(f"{item['Hisse']} (+%{item['Degisim']:.2f})")

    if yeni_alarmlar:
        st.error(f"🚨 +%{esik:.1f} ALARMI ({pazar}): " + " | ".join(yeni_alarmlar))
        if st.session_state.ses_aktif:
            tarayici_sesi_cal()

    tum_hisseler = yukselenler + dusenler
    aktif_kod = ""
    if tum_hisseler:
        secenekler = [x["Hisse"] for x in tum_hisseler]
        kayitli_hisse = st.session_state.grafik_secili.get(pazar, "")
        aktif_kod = kayitli_hisse if kayitli_hisse in secenekler else secenekler[0]

        c_graf1, c_graf2 = st.columns([2.2, 1.8])
        with c_graf1:
            st.markdown("##### 📊 Teknik Grafik & İndikatörler (Fiyat vs MA20)")
        with c_graf2:
            grafik_arama = st.text_input(
                "Grafik Hisse Kodu",
                value="",
                placeholder="Grafik için hisse kodu yazın (Örn: NVDA)...",
                label_visibility="collapsed",
                key=f"grafik_arama_kutu_{pazar}"
            ).strip().upper().replace(".IS", "")

        if grafik_arama and grafik_arama in secenekler and grafik_arama != aktif_kod:
            st.session_state.grafik_secili[pazar] = grafik_arama
            duruma_gore_url_guncelle()
            st.rerun()
        elif grafik_arama and grafik_arama not in secenekler:
            st.warning(f"'{grafik_arama}' mevcut {pazar} listesinde bulunamadı.")

        secili_veri = next((x for x in tum_hisseler if x["Hisse"] == aktif_kod), tum_hisseler[0])
        if secili_veri:
            simge = "$" if pazar == "ABD" else "₺"
            rsi_val = secili_veri.get("RSI", 50.0)
            rsi_etiket = "Aşırı Alım" if rsi_val >= 70 else ("Aşırı Satım" if rsi_val <= 30 else "Normal")
            ekstra = f" | Tavan: {secili_veri['Tavan']} / Taban: {secili_veri['Taban']}" if pazar == "BIST" else (f" (~{secili_veri['Anlik']*kur:.2f} ₺)" if kur else "")
            st.caption(
                f"**{aktif_kod}** • Anlık: **{simge}{secili_veri['Anlik']:.2f}** ({secili_veri['Degisim']:+.2f}%) | "
                f"**RSI(14):** {rsi_val} ({rsi_etiket}) | **MA20:** {simge}{secili_veri['MA20']:.2f} | **MA50:** {simge}{secili_veri['MA50']:.2f}{ekstra}"
            )
            grafik_ciz_vegalite(secili_veri["Seri"], secili_veri["MA20_Seri"], st.session_state.tema)

    ozel_kume = set(st.session_state.ozel_liste.get(pazar, []))
    ozel_hisseler = [x for x in tum_hisseler if x["Hisse"] in ozel_kume]

    st.caption("💡 Tablodaki herhangi bir hisseye **çift tıklayarak** grafiğini açabilir, başındaki **☆ / ⭐** simgesine basarak Özel Listenize ekleyebilirsiniz.")

    sekme_secenekleri = ["Yükselenler", "Düşenler", "Özel Liste"]
    sekme_etiketleri = {
        "Yükselenler": f"🟢 Yükselenler ({len(yukselenler)})",
        "Düşenler": f"🔴 Düşenler ({len(dusenler)})",
        "Özel Liste": f"⭐ Özel Liste ({len(ozel_hisseler)})"
    }

    if st.session_state.aktif_sekme not in sekme_secenekleri:
        st.session_state.aktif_sekme = "Yükselenler"

    secilen_sekme = st.radio(
        "Liste Seçimi",
        sekme_secenekleri,
        index=sekme_secenekleri.index(st.session_state.aktif_sekme),
        format_func=lambda s: sekme_etiketleri[s],
        horizontal=True,
        label_visibility="collapsed",
        key=f"sekme_secici_{pazar}"
    )

    if secilen_sekme != st.session_state.aktif_sekme:
        st.session_state.aktif_sekme = secilen_sekme
        duruma_gore_url_guncelle()

    if st.session_state.aktif_sekme == "Yükselenler":
        html_interaktif_tablo(yukselenler, pazar, aktif_kod, st.session_state.tema)
    elif st.session_state.aktif_sekme == "Düşenler":
        html_interaktif_tablo(dusenler, pazar, aktif_kod, st.session_state.tema)
    else:
        html_interaktif_tablo(ozel_hisseler, pazar, aktif_kod, st.session_state.tema)

canli_panel()
