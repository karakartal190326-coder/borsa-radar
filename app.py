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

def qp_liste_al(anahtar):
    val = qp.get(anahtar, "")
    if not val:
        return []
    return [x.strip().upper() for x in val.split(",") if x.strip()]

if "tema" not in st.session_state:
    st.session_state.tema = qp.get("tema", "Gece") if qp.get("tema") in ("Gece", "Gündüz") else "Gece"
if "aktif_pazar" not in st.session_state:
    st.session_state.aktif_pazar = qp.get("pazar", "ABD") if qp.get("pazar") in ("ABD", "BIST") else "ABD"
if "aktif_sekme" not in st.session_state:
    st.session_state.aktif_sekme = qp.get("sekme", "Yükselenler")
if st.session_state.aktif_sekme not in ("Yükselenler", "Düşenler", "Özel Liste"):
    st.session_state.aktif_sekme = "Yükselenler"

if "abd_hisseler" not in st.session_state:
    st.session_state.abd_hisseler = list(VARSAYILAN_ABD)
if "bist_hisseler" not in st.session_state:
    st.session_state.bist_hisseler = list(VARSAYILAN_BIST)
if "ozel_abd" not in st.session_state:
    st.session_state.ozel_abd = qp_liste_al("ozel_ABD")
if "ozel_bist" not in st.session_state:
    st.session_state.ozel_bist = qp_liste_al("ozel_BIST")
if "grafik_ABD" not in st.session_state:
    st.session_state.grafik_ABD = qp.get("grafik_ABD", "")
if "grafik_BIST" not in st.session_state:
    st.session_state.grafik_BIST = qp.get("grafik_BIST", "")
if "alarm_esigi" not in st.session_state:
    st.session_state.alarm_esigi = 4.0
if "ses_aktif" not in st.session_state:
    st.session_state.ses_aktif = True
if "uyarilan_hisseler" not in st.session_state:
    st.session_state.uyarilan_hisseler = set()

def tema_css_uygula(tema):
    if tema == "Gece":
        st.markdown(
            """
            <style>
            .stApp, [data-testid="stAppViewContainer"], [data-testid="stHeader"] {
                background-color: #0b0f19 !important;
                color: #f1f5f9 !important;
            }
            h1, h2, h3, p, span, label, div[data-testid="stMetricValue"], div[data-testid="stMetricLabel"] {
                color: #f1f5f9 !important;
            }
            div[data-testid="stMetric"] {
                background-color: #131a2a !important;
                border: 1px solid #263248 !important;
                padding: 12px 16px !important;
                border-radius: 10px !important;
            }
            .durum-kutu {
                background-color: #131a2a !important;
                border: 1px solid #2b4c7e !important;
                border-left: 4px solid #38bdf8 !important;
                color: #f8fafc !important;
                padding: 16px 18px !important;
                border-radius: 10px !important;
                font-weight: 600 !important;
                font-size: 0.95rem !important;
                margin-top: 2px !important;
            }
            .stButton > button, .stDownloadButton > button {
                background-color: #1e293b !important;
                color: #f8fafc !important;
                border: 1px solid #475569 !important;
                border-radius: 8px !important;
            }
            .stButton > button *, .stDownloadButton > button * {
                color: #f8fafc !important;
            }
            .stButton > button:hover, .stDownloadButton > button:hover {
                background-color: #334155 !important;
                border-color: #60a5fa !important;
            }
            input, div[data-baseweb="input"] > div, div[data-baseweb="base-input"],
            div[data-baseweb="select"] > div {
                background-color: #131a2a !important;
                color: #f8fafc !important;
                border-color: #334155 !important;
            }
            div[data-baseweb="select"] span, div[data-baseweb="select"] div,
            div[data-baseweb="select"] svg {
                color: #f8fafc !important;
                fill: #f8fafc !important;
            }
            div[data-baseweb="popover"],
            div[data-baseweb="popover"] > div,
            div[data-baseweb="popover"] div,
            div[data-baseweb="popover"] ul,
            div[data-baseweb="popover"] li,
            div[data-baseweb="menu"],
            div[data-baseweb="menu"] div,
            div[data-baseweb="menu"] ul,
            div[data-baseweb="menu"] li,
            ul[role="listbox"],
            ul[role="listbox"] li,
            li[role="option"],
            li[role="option"] div,
            li[role="option"] span {
                background-color: #131a2a !important;
                color: #f8fafc !important;
                border-color: #334155 !important;
            }
            li[role="option"]:hover,
            li[role="option"][aria-selected="true"],
            div[data-baseweb="menu"] li:hover {
                background-color: #2563eb !important;
                color: #ffffff !important;
            }
            details, [data-testid="stExpander"] {
                background-color: #131a2a !important;
                border: 1px solid #263248 !important;
                border-radius: 10px !important;
            }
            details summary, details summary span, details summary svg {
                color: #f1f5f9 !important;
                fill: #f1f5f9 !important;
            }
            [data-testid="stDataEditor"] {
                filter: invert(0.91) hue-rotate(180deg) contrast(1.05);
                border-radius: 8px !important;
                overflow: hidden !important;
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
            h1, h2, h3, p, span, label, div[data-testid="stMetricValue"], div[data-testid="stMetricLabel"] {
                color: #0f172a !important;
            }
            div[data-testid="stMetric"] {
                background-color: #ffffff !important;
                border: 1px solid #cbd5e1 !important;
                padding: 12px 16px !important;
                border-radius: 10px !important;
            }
            .durum-kutu {
                background-color: #eff6ff !important;
                border: 1px solid #bfdbfe !important;
                border-left: 4px solid #2563eb !important;
                color: #1e3a8a !important;
                padding: 16px 18px !important;
                border-radius: 10px !important;
                font-weight: 600 !important;
                font-size: 0.95rem !important;
                margin-top: 2px !important;
            }
            .stButton > button, .stDownloadButton > button {
                background-color: #ffffff !important;
                color: #0f172a !important;
                border: 1px solid #94a3b8 !important;
                border-radius: 8px !important;
            }
            .stButton > button *, .stDownloadButton > button * {
                color: #0f172a !important;
            }
            input, div[data-baseweb="input"] > div, div[data-baseweb="base-input"],
            div[data-baseweb="select"] > div {
                background-color: #ffffff !important;
                color: #0f172a !important;
                border-color: #cbd5e1 !important;
            }
            div[data-baseweb="popover"], div[data-baseweb="menu"], ul[role="listbox"], li[role="option"] {
                background-color: #ffffff !important;
                color: #0f172a !important;
            }
            li[role="option"]:hover {
                background-color: #e2e8f0 !important;
            }
            details, [data-testid="stExpander"] {
                background-color: #ffffff !important;
                border: 1px solid #cbd5e1 !important;
                border-radius: 10px !important;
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
    kazanc = fark.clip(lower=0).rolling(window=periyot).mean()
    kayip = (-fark.clip(upper=0)).rolling(window=periyot).mean()
    son_kayip = kayip.iloc[-1]
    if son_kayip == 0:
        return 100.0
    rs = kazanc.iloc[-1] / son_kayip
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

            ma20 = round(float(g_closes.tail(20).mean()), 2) if len(g_closes) >= 5 else round(float(g_closes.iloc[-1]), 2)
            ma50 = round(float(g_closes.tail(50).mean()), 2) if len(g_closes) >= 20 else ma20
            rsi_val = rsi_hesapla(g_closes.tolist(), 14)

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
                seri = [round(float(x), 2) for x in g_closes.tail(40).tolist()]
                gun_yuksek = float(df_g["High"].dropna().iloc[-1])
                gun_dusuk = float(df_g["Low"].dropna().iloc[-1])
                toplam_hacim = int(df_g["Volume"].dropna().iloc[-1])

            if onceki == 0:
                continue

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
                "RSI": rsi_val if rsi_val is not None else 50.0,
                "MA20": ma20,
                "MA50": ma50,
                "Hacim": toplam_hacim,
                "Yon": yon,
                "Seri": seri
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
            f'<c r="G{idx}" s="0"><v>{item["RSI"]}</v></c>'
            f'<c r="H{idx}" s="2"><v>{item["MA20"]}</v></c>'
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

def excel_bayt_olustur(yukselenler, dusenler, ozel_liste, pazar="ABD"):
    para_kodu = "$#,##0.00" if pazar == "ABD" else "[$TL-tr-TR] #,##0.00"
    content_types = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/worksheets/sheet2.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/worksheets/sheet3.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>'
    rels = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>'
    wb_rels = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet2.xml"/><Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet3.xml"/><Relationship Id="rId4" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>'
    workbook = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Yukselenler" sheetId="1" r:id="rId1"/><sheet name="Dusenler" sheetId="2" r:id="rId2"/><sheet name="OzelListe" sheetId="3" r:id="rId3"/></sheets></workbook>'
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
        zf.writestr("xl/worksheets/sheet3.xml", excel_sayfa_xml(ozel_liste))
    return buf.getvalue()

def grafik_ciz_vegalite(veri, tema):
    gece = (tema == "Gece")
    bg_renk = "#131a2a" if gece else "#ffffff"
    izgara_renk = "#263248" if gece else "#e2e8f0"
    metin_renk = "#cbd5e1" if gece else "#334155"
    fiyat_renk = "#38bdf8" if gece else "#2563eb"
    ma_renk = "#f59e0b" if gece else "#ea580c"

    seri = veri["Seri"]
    ma20 = veri["MA20"]
    uzun_veri = []
    for i, val in enumerate(seri):
        uzun_veri.append({"Adim": i, "Deger": val, "Seri": "Fiyat"})
        uzun_veri.append({"Adim": i, "Deger": ma20, "Seri": "MA20"})

    spec = {
        "background": bg_renk,
        "height": 220,
        "data": {"values": uzun_veri},
        "mark": {"type": "line", "strokeWidth": 2.2},
        "encoding": {
            "x": {
                "field": "Adim",
                "type": "quantitative",
                "title": None,
                "axis": {"gridColor": izgara_renk, "labelColor": metin_renk, "tickColor": izgara_renk, "domainColor": izgara_renk}
            },
            "y": {
                "field": "Deger",
                "type": "quantitative",
                "scale": {"zero": False},
                "title": None,
                "axis": {"gridColor": izgara_renk, "labelColor": metin_renk, "tickColor": izgara_renk, "domainColor": izgara_renk}
            },
            "color": {
                "field": "Seri",
                "type": "nominal",
                "scale": {"domain": ["Fiyat", "MA20"], "range": [fiyat_renk, ma_renk]},
                "legend": {"orient": "bottom", "title": None, "labelColor": metin_renk}
            }
        },
        "config": {
            "view": {"stroke": izgara_renk}
        }
    }
    st.vega_lite_chart(spec, use_container_width=True)

def yildizli_tablo_goster(kayitlar, ozel_anahtar, tablo_key):
    if not kayitlar:
        st.write("Bu listede hisse bulunamadı.")
        return

    mevcut_ozel = set(st.session_state[ozel_anahtar])
    df = pd.DataFrame(kayitlar).copy()
    df.insert(0, "⭐", df["Hisse"].apply(lambda h: h in mevcut_ozel))

    goster_sutunlar = ["⭐", "Hisse", "Anlik", "Degisim", "RSI", "MA20", "Onceki", "Yuksek", "Dusuk", "Hacim", "Yon"]
    df_goster = df[goster_sutunlar]

    duzenlenen = st.data_editor(
        df_goster,
        key=tablo_key,
        use_container_width=True,
        hide_index=True,
        disabled=["Hisse", "Anlik", "Degisim", "RSI", "MA20", "Onceki", "Yuksek", "Dusuk", "Hacim", "Yon"],
        column_config={
            "⭐": st.column_config.CheckboxColumn("⭐", help="Özel listeye ekle / çıkar", width="small"),
            "Degisim": st.column_config.NumberColumn("Değişim %", format="%.2f%%"),
            "RSI": st.column_config.NumberColumn("RSI(14)", format="%.1f"),
            "MA20": st.column_config.NumberColumn("MA20", format="%.2f"),
        }
    )

    degisti = False
    yeni_liste = list(st.session_state[ozel_anahtar])
    for _, row in duzenlenen.iterrows():
        h_kod = row["Hisse"]
        secili_mi = bool(row["⭐"])
        if secili_mi and h_kod not in yeni_liste:
            yeni_liste.append(h_kod)
            degisti = True
        elif not secili_mi and h_kod in yeni_liste:
            yeni_liste.remove(h_kod)
            degisti = True

    if degisti:
        st.session_state[ozel_anahtar] = yeni_liste
        st.query_params[ozel_anahtar] = ",".join(yeni_liste)
        st.rerun()

# --- ÜST BAŞLIK, TEMA SEÇİMİ VE EXCEL İNDİRME ---
ust1, ust2, ust3 = st.columns([2.2, 1.3, 1.1])
with ust1:
    st.title("📈 Borsa Radar Pro")
with ust2:
    secilen_tema = st.radio(
        "Tema",
        ["Gece", "Gündüz"],
        index=0 if st.session_state.tema == "Gece" else 1,
        format_func=lambda x: "🌙 Gece" if x == "Gece" else "☀️ Gündüz",
        horizontal=True,
        label_visibility="collapsed"
    )
    if secilen_tema != st.session_state.tema:
        st.session_state.tema = secilen_tema
        st.query_params["tema"] = secilen_tema
        st.rerun()
with ust3:
    excel_yer_tutucu = st.empty()

tema_css_uygula(st.session_state.tema)

col_p1, col_p2, col_p3 = st.columns([1.2, 1.2, 1.6])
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
        st.query_params["pazar"] = pazar_secim
        st.rerun()

with col_p2:
    otomatik_yenile = st.toggle("Canlı Yenile (20s)", value=True)
    st.session_state.ses_aktif = st.toggle("Sesli Alarm", value=st.session_state.ses_aktif)

with col_p3:
    yeni_esik = st.number_input("Alarm Eşiği (%)", min_value=0.5, max_value=20.0, value=st.session_state.alarm_esigi, step=0.5)
    if yeni_esik != st.session_state.alarm_esigi:
        st.session_state.alarm_esigi = yeni_esik
        st.session_state.uyarilan_hisseler.clear()

# --- HİSSE EKLE / ÇIKAR & ÖZEL LİSTE YÖNETİMİ ---
with st.expander("➕ Hisse Ekle / Çıkar & ⭐ Özel Liste Yönetimi"):
    anahtar = "abd_hisseler" if pazar_secim == "ABD" else "bist_hisseler"
    ozel_anahtar = "ozel_ABD" if pazar_secim == "ABD" else "ozel_BIST"

    c_ekle1, c_ekle2, c_ekle3, c_ekle4 = st.columns([2, 1, 1, 1.2])
    with c_ekle1:
        girilen_kod = st.text_input("Hisse Kodu", placeholder="Örn: THYAO veya NVDA", label_visibility="collapsed").strip().upper().replace(".IS", "")
    with c_ekle2:
        if st.button("Listeye Ekle", use_container_width=True) and girilen_kod:
            if girilen_kod not in st.session_state[anahtar]:
                st.session_state[anahtar].insert(0, girilen_kod)
                st.rerun()
    with c_ekle3:
        if st.button("Listeden Çıkar", use_container_width=True) and girilen_kod:
            if girilen_kod in st.session_state[anahtar]:
                st.session_state[anahtar].remove(girilen_kod)
                st.rerun()
    with c_ekle4:
        if st.button("⭐ Özele Ekle", use_container_width=True) and girilen_kod:
            if girilen_kod not in st.session_state[anahtar]:
                st.session_state[anahtar].insert(0, girilen_kod)
            if girilen_kod not in st.session_state[ozel_anahtar]:
                st.session_state[ozel_anahtar].append(girilen_kod)
                st.query_params[ozel_anahtar] = ",".join(st.session_state[ozel_anahtar])
            st.rerun()

    st.caption(f"Mevcut Özel Liste ({pazar_secim}): " + (", ".join(st.session_state[ozel_anahtar]) if st.session_state[ozel_anahtar] else "Henüz hisse eklenmedi (tablolardaki ⭐ kutucuğuna dokunarak ekleyebilirsiniz)"))

run_every = 20 if otomatik_yenile else None

@st.fragment(run_every=run_every)
def canli_panel():
    pazar = st.session_state.aktif_pazar
    esik = st.session_state.alarm_esigi
    ozel_anahtar = "ozel_ABD" if pazar == "ABD" else "ozel_BIST"
    grafik_anahtar = f"grafik_{pazar}"
    tum_semboller = list(dict.fromkeys(st.session_state["abd_hisseler" if pazar == "ABD" else "bist_hisseler"] + st.session_state[ozel_anahtar]))

    tr_saat, ny_saat, durum_metni = piyasa_durumu_getir(pazar)
    kur = dolar_tl_cek()

    m1, m2, m3 = st.columns([1, 1, 1.6])
    m1.metric("USD / TRY", f"{kur:.4f} ₺" if kur else "--.--")
    m2.metric("TR / NY Saat", f"{tr_saat.strftime('%H:%M')} | {ny_saat.strftime('%H:%M')}")
    m3.markdown(f'<div class="durum-kutu">{durum_metni}</div>', unsafe_allow_html=True)

    yukselenler, dusenler = tum_hisseleri_tara(tuple(tum_semboller), pazar, esik)
    tum_hisseler = yukselenler + dusenler
    ozel_kayitlar = [x for x in tum_hisseler if x["Hisse"] in st.session_state[ozel_anahtar]]

    if tum_hisseler:
        zaman = datetime.datetime.now().strftime("%Y%m%d_%H%M")
        excel_data = excel_bayt_olustur(yukselenler, dusenler, ozel_kayitlar, pazar)
        excel_yer_tutucu.download_button(
            label="📥 Excel İndir",
            data=excel_data,
            file_name=f"{pazar}_Radar_{zaman}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True
        )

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

    # Teknik Grafik & İndikatörler (Radio veya Selectbox yerine tema uyumlu kontrol)
    if tum_hisseler:
        secenekler = [x["Hisse"] for x in tum_hisseler]
        kayitli_hisse = st.session_state.get(grafik_anahtar, "")
        varsayilan_idx = secenekler.index(kayitli_hisse) if kayitli_hisse in secenekler else 0

        secili = st.selectbox(
            "📊 Teknik Grafik & İndikatörler (Fiyat vs MA20)",
            secenekler,
            index=varsayilan_idx,
            key=f"sb_{pazar}"
        )
        if secili != st.session_state.get(grafik_anahtar, ""):
            st.session_state[grafik_anahtar] = secili
            st.query_params[grafik_anahtar] = secili

        secili_veri = next((x for x in tum_hisseler if x["Hisse"] == secili), None)
        if secili_veri:
            simge = "$" if pazar == "ABD" else "₺"
            rsi_s = secili_veri["RSI"]
            rsi_etiket = "Aşırı Alım" if rsi_s >= 70 else ("Aşırı Satım" if rsi_s <= 30 else "Normal")
            ekstra = f" | Tavan: {secili_veri['Tavan']} / Taban: {secili_veri['Taban']}" if pazar == "BIST" else (f" (~{secili_veri['Anlik']*kur:.2f} ₺)" if kur else "")
            st.caption(
                f"**{secili}** • Anlık: **{simge}{secili_veri['Anlik']:.2f}** ({secili_veri['Degisim']:+.2f}%) | "
                f"**RSI(14):** {rsi_s} ({rsi_etiket}) | **MA20:** {simge}{secili_veri['MA20']:.2f} | **MA50:** {simge}{secili_veri['MA50']:.2f}{ekstra}"
            )
            grafik_ciz_vegalite(secili_veri, st.session_state.tema)

    # Kaldığı Yerden Devam Eden Sekme Yapısı
    if st.session_state.aktif_sekme not in ("Yükselenler", "Düşenler", "Özel Liste"):
        st.session_state.aktif_sekme = "Yükselenler"

    sekme_etiketleri = {
        "Yükselenler": f"🟢 Yükselenler ({len(yukselenler)})",
        "Düşenler": f"🔴 Düşenler ({len(dusenler)})",
        "Özel Liste": f"⭐ Özel Liste ({len(ozel_kayitlar)})"
    }

    secilen_sekme = st.radio(
        "Liste Seçimi",
        ["Yükselenler", "Düşenler", "Özel Liste"],
        index=["Yükselenler", "Düşenler", "Özel Liste"].index(st.session_state.aktif_sekme),
        format_func=lambda k: sekme_etiketleri[k],
        horizontal=True,
        label_visibility="collapsed"
    )
    if secilen_sekme != st.session_state.aktif_sekme:
        st.session_state.aktif_sekme = secilen_sekme
        st.query_params["sekme"] = secilen_sekme
        st.rerun()

    if st.session_state.aktif_sekme == "Yükselenler":
        yildizli_tablo_goster(yukselenler, ozel_anahtar, f"tbl_yuk_{pazar}")
    elif st.session_state.aktif_sekme == "Düşenler":
        yildizli_tablo_goster(dusenler, ozel_anahtar, f"tbl_dus_{pazar}")
    else:
        yildizli_tablo_goster(ozel_kayitlar, ozel_anahtar, f"tbl_ozel_{pazar}")

canli_panel()
