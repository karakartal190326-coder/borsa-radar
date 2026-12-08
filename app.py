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

if "abd_hisseler" not in st.session_state:
    st.session_state.abd_hisseler = list(VARSAYILAN_ABD)
if "bist_hisseler" not in st.session_state:
    st.session_state.bist_hisseler = list(VARSAYILAN_BIST)
if "ozel_liste" not in st.session_state:
    st.session_state.ozel_liste = ["THYAO", "ASELS", "NVDA", "TSLA"]
if "alarm_esigi" not in st.session_state:
    st.session_state.alarm_esigi = 4.0
if "ses_aktif" not in st.session_state:
    st.session_state.ses_aktif = True
if "aktif_pazar" not in st.session_state:
    st.session_state.aktif_pazar = "ABD"
if "uyarilan_hisseler" not in st.session_state:
    st.session_state.uyarilan_hisseler = set()
if "tema_modu" not in st.session_state:
    st.session_state.tema_modu = "🌙 Gece"

def tema_css_uygula(gece_mi):
    if gece_mi:
        st.markdown(
            """
            <style>
            .stApp, [data-testid="stAppViewContainer"], [data-testid="stHeader"] {
                background-color: #0b0f19 !important;
                color: #f1f5f9 !important;
            }
            h1, h2, h3, h4, p, span, label, [data-testid="stMetricValue"], [data-testid="stMetricLabel"] {
                color: #f1f5f9 !important;
            }
            .stButton > button, .stDownloadButton > button {
                background-color: #1e293b !important;
                color: #f8fafc !important;
                border: 1px solid #475569 !important;
            }
            .stButton > button:hover, .stDownloadButton > button:hover {
                background-color: #334155 !important;
                border-color: #60a5fa !important;
            }
            div[data-baseweb="select"] > div {
                background-color: #1e293b !important;
                color: #f8fafc !important;
                border-color: #475569 !important;
            }
            div[data-baseweb="select"] span, div[data-baseweb="select"] svg {
                color: #f8fafc !important;
                fill: #f8fafc !important;
            }
            div[data-baseweb="popover"],
            div[data-baseweb="popover"] > div,
            ul[data-baseweb="menu"],
            ul[role="listbox"],
            div[role="listbox"] {
                background-color: #1e293b !important;
                color: #f8fafc !important;
                border: 1px solid #475569 !important;
            }
            li[role="option"],
            div[role="option"],
            ul[data-baseweb="menu"] li {
                background-color: #1e293b !important;
                color: #f8fafc !important;
            }
            li[role="option"]:hover,
            div[role="option"]:hover,
            ul[data-baseweb="menu"] li:hover,
            li[aria-selected="true"] {
                background-color: #334155 !important;
                color: #ffffff !important;
            }
            div[data-baseweb="input"] > div, input {
                background-color: #1e293b !important;
                color: #f8fafc !important;
                border-color: #475569 !important;
            }
            button[aria-label="Step down"], button[aria-label="Step up"] {
                background-color: #1e293b !important;
                color: #f8fafc !important;
                border-color: #475569 !important;
            }
            [data-testid="stExpander"] {
                background-color: #111827 !important;
                border: 1px solid #334155 !important;
            }
            [data-testid="stAlert"] {
                background-color: #1e293b !important;
                color: #f8fafc !important;
                border: 1px solid #3b82f6 !important;
            }
            [data-testid="stAlert"] * {
                color: #f8fafc !important;
            }
            .durum-kutu {
                background-color: #1e293b !important;
                color: #e2e8f0 !important;
                border: 1px solid #3b82f6 !important;
                border-left: 5px solid #3b82f6 !important;
                padding: 12px 16px;
                border-radius: 8px;
                font-weight: 600;
                font-size: 0.95rem;
                margin-top: 8px;
            }
            [data-testid="stDataFrame"] {
                background-color: #111827 !important;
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
            h1, h2, h3, h4, p, span, label, [data-testid="stMetricValue"], [data-testid="stMetricLabel"] {
                color: #0f172a !important;
            }
            .stButton > button, .stDownloadButton > button {
                background-color: #ffffff !important;
                color: #0f172a !important;
                border: 1px solid #cbd5e1 !important;
            }
            .stButton > button:hover, .stDownloadButton > button:hover {
                background-color: #e2e8f0 !important;
                border-color: #2563eb !important;
            }
            div[data-baseweb="select"] > div, div[data-baseweb="input"] > div, input {
                background-color: #ffffff !important;
                color: #0f172a !important;
                border-color: #cbd5e1 !important;
            }
            div[data-baseweb="popover"],
            ul[data-baseweb="menu"],
            ul[role="listbox"],
            div[role="listbox"],
            li[role="option"],
            div[role="option"] {
                background-color: #ffffff !important;
                color: #0f172a !important;
            }
            li[role="option"]:hover,
            div[role="option"]:hover,
            li[aria-selected="true"] {
                background-color: #e2e8f0 !important;
                color: #0f172a !important;
            }
            .durum-kutu {
                background-color: #eff6ff !important;
                color: #1e3a8a !important;
                border: 1px solid #93c5fd !important;
                border-left: 5px solid #2563eb !important;
                padding: 12px 16px;
                border-radius: 8px;
                font-weight: 600;
                font-size: 0.95rem;
                margin-top: 8px;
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

def rsi_ve_ma_hesapla(seri):
    s = pd.Series(seri, dtype=float)
    ma20 = round(float(s.tail(20).mean()), 2) if len(s) >= 2 else round(float(s.iloc[-1]), 2)
    ma50 = round(float(s.tail(50).mean()), 2) if len(s) >= 2 else ma20
    if len(s) < 15:
        return 50.0, "Nötr", ma20, ma50
    delta = s.diff()
    gain = delta.clip(lower=0).ewm(alpha=1/14, min_periods=14, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1/14, min_periods=14, adjust=False).mean()
    rs = gain / loss.replace(0, float("nan"))
    rsi_seri = 100 - (100 / (1 + rs))
    son_rsi = rsi_seri.iloc[-1]
    if pd.isna(son_rsi):
        son_rsi = 100.0 if loss.iloc[-1] == 0 else 50.0
    rsi_val = round(float(son_rsi), 1)
    if rsi_val >= 70:
        etiket = f"{rsi_val} (Aşırı Alım)"
    elif rsi_val <= 30:
        etiket = f"{rsi_val} (Aşırı Satım)"
    else:
        etiket = f"{rsi_val} (Nötr)"
    return rsi_val, etiket, ma20, ma50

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

            teknik_seri = [float(x) for x in g_closes.tolist()] + [son_fiyat]
            rsi_val, rsi_etiket, ma20, ma50 = rsi_ve_ma_hesapla(teknik_seri)
            ma20_seri = pd.Series(seri).rolling(window=min(20, max(2, len(seri))), min_periods=1).mean().round(2).tolist()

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
                "RSI": rsi_val,
                "RSI_Durum": rsi_etiket,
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

def tablo_goster_ve_sec(kayitlar, sutunlar, anahtar_key, tema_renk):
    df = pd.DataFrame(kayitlar)[sutunlar].copy()
    df.insert(0, "⭐", df["Hisse"].isin(st.session_state.ozel_liste))

    edited = st.data_editor(
        df,
        column_config={
            "⭐": st.column_config.CheckboxColumn("⭐", help="Özel listeye ekle/çıkar", width="small"),
            "Hisse": st.column_config.TextColumn("Hisse", disabled=True),
            "Anlik": st.column_config.NumberColumn("Anlık", disabled=True, format="%.2f"),
            "Degisim": st.column_config.NumberColumn("Değişim %", disabled=True, format="%+.2f%%"),
            "RSI_Durum": st.column_config.TextColumn("RSI(14)", disabled=True),
            "MA20": st.column_config.NumberColumn("MA20", disabled=True, format="%.2f"),
            "Onceki": st.column_config.NumberColumn("Önceki", disabled=True, format="%.2f"),
            "Yuksek": st.column_config.NumberColumn("Yüksek", disabled=True, format="%.2f"),
            "Dusuk": st.column_config.NumberColumn("Düşük", disabled=True, format="%.2f"),
            "Hacim": st.column_config.NumberColumn("Hacim", disabled=True, format="%d"),
            "Yon": st.column_config.TextColumn("Durum / Yön", disabled=True),
        },
        use_container_width=True,
        hide_index=True,
        key=f"{anahtar_key}_{tema_renk}"
    )

    degisiklik_var = False
    for _, row in edited.iterrows():
        kod = row["Hisse"]
        secili_mi = bool(row["⭐"])
        if secili_mi and kod not in st.session_state.ozel_liste:
            st.session_state.ozel_liste.insert(0, kod)
            degisiklik_var = True
        elif not secili_mi and kod in st.session_state.ozel_liste:
            st.session_state.ozel_liste.remove(kod)
            degisiklik_var = True

    if degisiklik_var:
        st.rerun()

# --- ÜST BAŞLIK, TEMA VE EXCEL ---
baslik_col, tema_col, excel_col = st.columns([2.2, 1.1, 0.9])
with baslik_col:
    st.title("📈 Borsa Radar Pro")
with tema_col:
    secilen_tema = st.radio(
        "Tema",
        ["🌙 Gece", "☀️ Gündüz"],
        horizontal=True,
        index=0 if st.session_state.tema_modu == "🌙 Gece" else 1,
        label_visibility="collapsed"
    )
    st.session_state.tema_modu = secilen_tema
with excel_col:
    excel_yer_tutucu = st.empty()

gece_aktif = (st.session_state.tema_modu == "🌙 Gece")
tema_css_uygula(gece_aktif)
tema_kodu = "dark" if gece_aktif else "light"

col_p1, col_p2, col_p3 = st.columns([1.2, 1.2, 1.6])
with col_p1:
    pazar_secim = st.radio("Pazar Seçimi", ["ABD", "BIST"], horizontal=True, label_visibility="collapsed")
    st.session_state.aktif_pazar = pazar_secim

with col_p2:
    otomatik_yenile = st.toggle("Canlı Yenile (20s)", value=True)
    st.session_state.ses_aktif = st.toggle("Sesli Alarm", value=st.session_state.ses_aktif)

with col_p3:
    yeni_esik = st.number_input("Alarm Eşiği (%)", min_value=0.5, max_value=20.0, value=st.session_state.alarm_esigi, step=0.5)
    if yeni_esik != st.session_state.alarm_esigi:
        st.session_state.alarm_esigi = yeni_esik
        st.session_state.uyarilan_hisseler.clear()

with st.expander("➕ Hisse Ekle / Çıkar & ⭐ Özel Liste Yönetimi"):
    c_ekle1, c_ekle2, c_ekle3 = st.columns([2, 1, 1])
    anahtar = "abd_hisseler" if pazar_secim == "ABD" else "bist_hisseler"
    with c_ekle1:
        girilen_kod = st.text_input("Hisse Kodu", placeholder="Örn: THYAO veya NVDA", label_visibility="collapsed").strip().upper().replace(".IS", "")
    with c_ekle2:
        if st.button("Pazara Ekle", use_container_width=True) and girilen_kod:
            if girilen_kod not in st.session_state[anahtar]:
                st.session_state[anahtar].insert(0, girilen_kod)
                st.rerun()
    with c_ekle3:
        if st.button("Pazardan Çıkar", use_container_width=True) and girilen_kod:
            if girilen_kod in st.session_state[anahtar]:
                st.session_state[anahtar].remove(girilen_kod)
                st.rerun()

    ozel_metin = st.text_input(
        "⭐ Özel İzleme Listeniz (Virgülle ayırarak toplu düzenleyebilirsiniz)",
        value=", ".join(st.session_state.ozel_liste)
    )
    if st.button("⭐ Özel Listeyi Kaydet", use_container_width=True):
        temiz = [x.strip().upper().replace(".IS", "") for x in ozel_metin.split(",") if x.strip()]
        st.session_state.ozel_liste = list(dict.fromkeys(temiz))
        st.rerun()

run_every = 20 if otomatik_yenile else None

@st.fragment(run_every=run_every)
def canli_panel():
    pazar = st.session_state.aktif_pazar
    esik = st.session_state.alarm_esigi
    pazar_listesi = st.session_state["abd_hisseler"] if pazar == "ABD" else st.session_state["bist_hisseler"]
    birlesik_liste = tuple(dict.fromkeys(pazar_listesi + st.session_state.ozel_liste))

    tr_saat, ny_saat, durum_metni = piyasa_durumu_getir(pazar)
    kur = dolar_tl_cek()

    m1, m2, m3 = st.columns(3)
    m1.metric("USD / TRY", f"{kur:.4f} ₺" if kur else "--.--")
    m2.metric("TR / NY Saat", f"{tr_saat.strftime('%H:%M')} | {ny_saat.strftime('%H:%M')}")
    m3.markdown(f'<div class="durum-kutu">ℹ️ {saxutils.escape(durum_metni)}</div>', unsafe_allow_html=True)

    yukselenler_tum, dusenler_tum = tum_hisseleri_tara(birlesik_liste, pazar, esik)

    if yukselenler_tum or dusenler_tum:
        zaman = datetime.datetime.now().strftime("%Y%m%d_%H%M")
        excel_data = excel_bayt_olustur(yukselenler_tum, dusenler_tum, pazar)
        excel_yer_tutucu.download_button(
            label="📥 Excel İndir",
            data=excel_data,
            file_name=f"{pazar}_Radar_{zaman}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True
        )

    yukselenler = [x for x in yukselenler_tum if x["Hisse"] in pazar_listesi]
    dusenler = [x for x in dusenler_tum if x["Hisse"] in pazar_listesi]
    ozel_kayitlar = [x for x in (yukselenler_tum + dusenler_tum) if x["Hisse"] in st.session_state.ozel_liste]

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
    if tum_hisseler:
        secenekler = [x["Hisse"] for x in tum_hisseler]
        secili = st.selectbox("📊 Teknik Grafik & İndikatörler (Fiyat vs MA20)", secenekler, index=0)
        secili_veri = next((x for x in tum_hisseler if x["Hisse"] == secili), None)
        if secili_veri:
            simge = "$" if pazar == "ABD" else "₺"
            ekstra = f" | Tavan: {secili_veri['Tavan']} / Taban: {secili_veri['Taban']}" if pazar == "BIST" else (f" (~{secili_veri['Anlik']*kur:.2f} ₺)" if kur else "")
            st.caption(
                f"**{secili}** • Anlık: **{simge}{secili_veri['Anlik']:.2f}** ({secili_veri['Degisim']:+.2f}%) | "
                f"RSI(14): **{secili_veri['RSI_Durum']}** | MA20: **{simge}{secili_veri['MA20']:.2f}** | MA50: **{simge}{secili_veri['MA50']:.2f}**{ekstra}"
            )
            grafik_df = pd.DataFrame({
                "Fiyat": secili_veri["Seri"],
                "MA20": secili_veri["MA20_Seri"]
            })
            st.line_chart(grafik_df, height=230, color=["#3b82f6", "#f59e0b"])

    tab_ozel, tab1, tab2 = st.tabs([
        f"⭐ Özel Liste ({len(ozel_kayitlar)})",
        f"🟢 Yükselenler ({len(yukselenler)})",
        f"🔴 Düşenler ({len(dusenler)})"
    ])
    gosterilecek_sutunlar = ["Hisse", "Anlik", "Degisim", "RSI_Durum", "MA20", "Onceki", "Yuksek", "Dusuk", "Hacim", "Yon"]

    with tab_ozel:
        if ozel_kayitlar:
            tablo_goster_ve_sec(ozel_kayitlar, gosterilecek_sutunlar, "ed_ozel", tema_kodu)
        else:
            st.write("Özel listenizde henüz hisse yok. Diğer sekmelerdeki ⭐ kutucuğuna basarak ekleyebilirsiniz.")

    with tab1:
        if yukselenler:
            tablo_goster_ve_sec(yukselenler, gosterilecek_sutunlar, "ed_yuk", tema_kodu)
        else:
            st.write("Yükselen hisse bulunamadı.")

    with tab2:
        if dusenler:
            tablo_goster_ve_sec(dusenler, gosterilecek_sutunlar, "ed_dus", tema_kodu)
        else:
            st.write("Düşen hisse bulunamadı.")

canli_panel()
