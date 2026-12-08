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

def qp_oku(anahtar, varsayilan=""):
    try:
        val = st.query_params.get(anahtar, varsayilan)
        return str(val) if val is not None else varsayilan
    except Exception:
        return varsayilan

def qp_yaz(anahtar, deger):
    try:
        if deger:
            st.query_params[anahtar] = str(deger)
        elif anahtar in st.query_params:
            del st.query_params[anahtar]
    except Exception:
        pass

if "tema" not in st.session_state:
    t_qp = qp_oku("tema", "Gece")
    st.session_state.tema = t_qp if t_qp in ("Gece", "Gündüz") else "Gece"

if "aktif_pazar" not in st.session_state:
    p_qp = qp_oku("pazar", "ABD")
    st.session_state.aktif_pazar = p_qp if p_qp in ("ABD", "BIST") else "ABD"

if "aktif_sekme" not in st.session_state:
    s_qp = qp_oku("sekme", "Yükselenler")
    st.session_state.aktif_sekme = s_qp if s_qp in ("Yükselenler", "Düşenler", "Özel Liste") else "Yükselenler"
elif st.session_state.aktif_sekme not in ("Yükselenler", "Düşenler", "Özel Liste"):
    st.session_state.aktif_sekme = "Yükselenler"

if "grafik_secili" not in st.session_state or not isinstance(st.session_state.grafik_secili, dict):
    st.session_state.grafik_secili = {
        "ABD": qp_oku("grafik_ABD", ""),
        "BIST": qp_oku("grafik_BIST", "")
    }
else:
    st.session_state.grafik_secili.setdefault("ABD", qp_oku("grafik_ABD", ""))
    st.session_state.grafik_secili.setdefault("BIST", qp_oku("grafik_BIST", ""))

if "ozel_liste" not in st.session_state or not isinstance(st.session_state.ozel_liste, dict):
    abd_ozel = [x for x in qp_oku("ozel_ABD", "").split(",") if x]
    bist_ozel = [x for x in qp_oku("ozel_BIST", "").split(",") if x]
    st.session_state.ozel_liste = {"ABD": abd_ozel, "BIST": bist_ozel}
else:
    st.session_state.ozel_liste.setdefault("ABD", [])
    st.session_state.ozel_liste.setdefault("BIST", [])

if "abd_hisseler" not in st.session_state:
    st.session_state.abd_hisseler = list(dict.fromkeys(st.session_state.ozel_liste["ABD"] + VARSAYILAN_ABD))
if "bist_hisseler" not in st.session_state:
    st.session_state.bist_hisseler = list(dict.fromkeys(st.session_state.ozel_liste["BIST"] + VARSAYILAN_BIST))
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
            [data-testid="stSidebar"] {
                background-color: #111827 !important;
            }
            h1, h2, h3, p, span, label, [data-testid="stMetricValue"], [data-testid="stMetricLabel"] {
                color: #f1f5f9 !important;
            }
            .stButton > button, .stDownloadButton > button {
                background-color: #1e293b !important;
                color: #f8fafc !important;
                border: 1px solid #334155 !important;
            }
            .stButton > button:hover, .stDownloadButton > button:hover {
                background-color: #334155 !important;
                color: #ffffff !important;
                border-color: #475569 !important;
            }
            .stButton > button p, .stDownloadButton > button p {
                color: #f8fafc !important;
            }
            input, [data-baseweb="input"], [data-baseweb="base-input"] {
                background-color: #1e293b !important;
                color: #f8fafc !important;
                border-color: #334155 !important;
            }
            [data-testid="stExpander"] {
                background-color: #111827 !important;
                border: 1px solid #1e293b !important;
                border-radius: 8px !important;
            }
            [data-testid="stExpander"] summary, [data-testid="stExpander"] summary span {
                color: #f1f5f9 !important;
            }
            [data-testid="stDataEditor"] {
                filter: invert(0.91) hue-rotate(180deg);
                border-radius: 8px;
                overflow: hidden;
            }
            .durum-kutu {
                background-color: #1e293b;
                color: #e2e8f0;
                border: 1px solid #334155;
                border-left: 4px solid #38bdf8;
                padding: 12px 14px;
                border-radius: 8px;
                font-size: 0.92rem;
                font-weight: 500;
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
            h1, h2, h3, p, span, label, [data-testid="stMetricValue"], [data-testid="stMetricLabel"] {
                color: #0f172a !important;
            }
            .stButton > button, .stDownloadButton > button {
                background-color: #ffffff !important;
                color: #0f172a !important;
                border: 1px solid #cbd5e1 !important;
            }
            .stButton > button:hover, .stDownloadButton > button:hover {
                background-color: #e2e8f0 !important;
            }
            .durum-kutu {
                background-color: #e0f2fe;
                color: #0c4a6e;
                border: 1px solid #bae6fd;
                border-left: 4px solid #0284c7;
                padding: 12px 14px;
                border-radius: 8px;
                font-size: 0.92rem;
                font-weight: 500;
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

def rsi_hesapla(seri, periyot=14):
    if len(seri) < periyot + 1:
        return None
    fark = seri.diff()
    kazanc = fark.clip(lower=0).ewm(alpha=1/periyot, min_periods=periyot).mean()
    kayip = (-fark.clip(upper=0)).ewm(alpha=1/periyot, min_periods=periyot).mean()
    son_kayip = float(kayip.iloc[-1])
    if son_kayip == 0:
        return 100.0
    rs = float(kazanc.iloc[-1]) / son_kayip
    return round(100.0 - (100.0 / (1.0 + rs)), 1)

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

            rsi_deger = rsi_hesapla(g_closes, 14)
            ma20_deger = round(float(g_closes.tail(20).mean()), 2) if len(g_closes) >= 5 else None
            ma50_deger = round(float(g_closes.tail(50).mean()), 2) if len(g_closes) >= 20 else None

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
                "RSI": rsi_deger,
                "MA20": ma20_deger,
                "MA50": ma50_deger,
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
        rsi_val = item["RSI"] if item["RSI"] is not None else 0
        ma20_val = item["MA20"] if item["MA20"] is not None else 0
        row_cells = (
            f'<c r="A{idx}" s="6" t="inlineStr"><is><t>{saxutils.escape(item["Hisse"])}</t></is></c>'
            f'<c r="B{idx}" s="2"><v>{item["Onceki"]}</v></c>'
            f'<c r="C{idx}" s="2"><v>{item["Anlik"]}</v></c>'
            f'<c r="D{idx}" s="2"><v>{item["Yuksek"]}</v></c>'
            f'<c r="E{idx}" s="2"><v>{item["Dusuk"]}</v></c>'
            f'<c r="F{idx}" s="{deg_style}"><v>{item["Degisim"]}</v></c>'
            f'<c r="G{idx}" s="5"><v>{rsi_val}</v></c>'
            f'<c r="H{idx}" s="2"><v>{ma20_val}</v></c>'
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

def ozel_liste_kaydet(pazar, yeni_liste):
    temiz = list(dict.fromkeys([x.strip().upper() for x in yeni_liste if x.strip()]))
    st.session_state.ozel_liste[pazar] = temiz
    qp_yaz(f"ozel_{pazar}", ",".join(temiz))

def tablo_goster(kayitlar, pazar, tablo_key):
    if not kayitlar:
        st.info("Bu listede hisse bulunamadı.")
        return

    mevcut_ozel = set(st.session_state.ozel_liste.get(pazar, []))
    satirlar = []
    for item in kayitlar:
        satirlar.append({
            "⭐": item["Hisse"] in mevcut_ozel,
            "Hisse": item["Hisse"],
            "Anlik": item["Anlik"],
            "Degisim": item["Degisim"],
            "RSI": item["RSI"],
            "MA20": item["MA20"],
            "Onceki": item["Onceki"],
            "Yuksek": item["Yuksek"],
            "Dusuk": item["Dusuk"],
            "Hacim": item["Hacim"],
            "Yon": item["Yon"]
        })

    df = pd.DataFrame(satirlar)
    duzenlenen = st.data_editor(
        df,
        key=f"editor_{pazar}_{tablo_key}",
        use_container_width=True,
        hide_index=True,
        disabled=["Hisse", "Anlik", "Degisim", "RSI", "MA20", "Onceki", "Yuksek", "Dusuk", "Hacim", "Yon"],
        column_config={
            "⭐": st.column_config.CheckboxColumn("⭐", help="Özel Listeye Ekle/Çıkar", width="small"),
            "Anlik": st.column_config.NumberColumn("Anlık", format="%.2f"),
            "Degisim": st.column_config.NumberColumn("Değişim %", format="%.2f%%"),
            "RSI": st.column_config.NumberColumn("RSI(14)", format="%.1f"),
            "MA20": st.column_config.NumberColumn("MA20", format="%.2f"),
        }
    )

    degisti = False
    yeni_ozel = list(st.session_state.ozel_liste.get(pazar, []))
    for _, row in duzenlenen.iterrows():
        kod = row["Hisse"]
        secili_mi = bool(row["⭐"])
        if secili_mi and kod not in yeni_ozel:
            yeni_ozel.append(kod)
            degisti = True
        elif not secili_mi and kod in yeni_ozel:
            yeni_ozel.remove(kod)
            degisti = True

    if degisti:
        ozel_liste_kaydet(pazar, yeni_ozel)
        st.rerun()

def grafik_ciz_vegalite(seri, ma20_val, tema):
    gece_mi = (tema == "Gece")
    bg_renk = "#131a2a" if gece_mi else "#ffffff"
    grid_renk = "#263248" if gece_mi else "#e2e8f0"
    yazi_renk = "#cbd5e1" if gece_mi else "#334155"
    fiyat_renk = "#38bdf8" if gece_mi else "#0284c7"
    ma_renk = "#f59e0b" if gece_mi else "#d97706"

    veri_listesi = []
    for i, val in enumerate(seri):
        veri_listesi.append({"Adım": i, "Değer": val, "Seri": "Fiyat"})
        if ma20_val is not None:
            veri_listesi.append({"Adım": i, "Değer": ma20_val, "Seri": "MA20"})

    spec = {
        "background": bg_renk,
        "height": 230,
        "mark": {"type": "line", "strokeWidth": 2.2},
        "encoding": {
            "x": {
                "field": "Adım",
                "type": "quantitative",
                "axis": {
                    "title": None,
                    "gridColor": grid_renk,
                    "domainColor": grid_renk,
                    "tickColor": grid_renk,
                    "labelColor": yazi_renk
                }
            },
            "y": {
                "field": "Değer",
                "type": "quantitative",
                "scale": {"zero": False},
                "axis": {
                    "title": None,
                    "gridColor": grid_renk,
                    "domainColor": grid_renk,
                    "tickColor": grid_renk,
                    "labelColor": yazi_renk
                }
            },
            "color": {
                "field": "Seri",
                "type": "nominal",
                "scale": {"domain": ["Fiyat", "MA20"], "range": [fiyat_renk, ma_renk]},
                "legend": {"orient": "bottom", "title": None, "labelColor": yazi_renk}
            }
        }
    }
    st.vega_lite_chart(pd.DataFrame(veri_listesi), spec, use_container_width=True)

# --- ÜST BAŞLIK, TEMA & EXCEL İNDİR ---
ust_sol, ust_orta, ust_sag = st.columns([2.2, 1.3, 1.3])
with ust_sol:
    st.title("📈 Borsa Radar Pro")

with ust_orta:
    tema_sec = st.radio(
        "Tema",
        ["Gece", "Gündüz"],
        index=0 if st.session_state.tema == "Gece" else 1,
        horizontal=True,
        format_func=lambda x: "🌙 Gece" if x == "Gece" else "☀️ Gündüz",
        label_visibility="collapsed"
    )
    if tema_sec != st.session_state.tema:
        st.session_state.tema = tema_sec
        qp_yaz("tema", tema_sec)
        st.rerun()

tema_css_uygula(st.session_state.tema)

with ust_sag:
    p_aktif = st.session_state.aktif_pazar
    e_aktif = st.session_state.alarm_esigi
    l_aktif = tuple(st.session_state["abd_hisseler"] if p_aktif == "ABD" else st.session_state["bist_hisseler"])
    yuk_ust, dus_ust = tum_hisseleri_tara(l_aktif, p_aktif, e_aktif)
    if yuk_ust or dus_ust:
        zaman_ust = datetime.datetime.now().strftime("%Y%m%d_%H%M")
        excel_ust = excel_bayt_olustur(yuk_ust, dus_ust, p_aktif)
        st.download_button(
            label="📥 Excel İndir",
            data=excel_ust,
            file_name=f"{p_aktif}_Radar_{zaman_ust}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True
        )

# --- KONTROL ÇUBUĞU ---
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
        qp_yaz("pazar", pazar_secim)
        st.rerun()

with col_p2:
    otomatik_yenile = st.toggle("Canlı Yenile (20s)", value=True)
    st.session_state.ses_aktif = st.toggle("Sesli Alarm", value=st.session_state.ses_aktif)

with col_p3:
    yeni_esik = st.number_input("Alarm Eşiği (%)", min_value=0.5, max_value=20.0, value=st.session_state.alarm_esigi, step=0.5)
    if yeni_esik != st.session_state.alarm_esigi:
        st.session_state.alarm_esigi = yeni_esik
        st.session_state.uyarilan_hisseler.clear()

# --- HİSSE EKLE / ÇIKAR & ÖZEL LİSTE ---
with st.expander("➕ Hisse Ekle / Çıkar & ⭐ Özel Liste Yönetimi"):
    anahtar = "abd_hisseler" if pazar_secim == "ABD" else "bist_hisseler"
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
            mevcut_oz = st.session_state.ozel_liste.get(pazar_secim, [])
            if girilen_kod in mevcut_oz:
                mevcut_oz.remove(girilen_kod)
                ozel_liste_kaydet(pazar_secim, mevcut_oz)
            st.rerun()
    with c_ekle4:
        if st.button("⭐ Özel Ekle", use_container_width=True) and girilen_kod:
            if girilen_kod not in st.session_state[anahtar]:
                st.session_state[anahtar].insert(0, girilen_kod)
            mevcut_oz = st.session_state.ozel_liste.get(pazar_secim, [])
            if girilen_kod not in mevcut_oz:
                mevcut_oz.insert(0, girilen_kod)
                ozel_liste_kaydet(pazar_secim, mevcut_oz)
            st.rerun()

    st.caption(f"Mevcut Özel Liste ({pazar_secim}): " + (", ".join(st.session_state.ozel_liste.get(pazar_secim, [])) or "Henüz hisse seçilmedi"))

# --- CANLI AKIŞ PANELİ ---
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
    with m3:
        st.markdown(f'<div class="durum-kutu">{durum_metni}</div>', unsafe_allow_html=True)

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

    # Teknik Grafik & İndikatörler (Açılır liste yerine her modda net okunabilir şerit seçici)
    tum_hisseler = yukselenler + dusenler
    if tum_hisseler:
        secenekler = [x["Hisse"] for x in tum_hisseler]
        kayitli_hisse = st.session_state.grafik_secili.get(pazar, "")
        if kayitli_hisse not in secenekler:
            kayitli_hisse = secenekler[0]
            st.session_state.grafik_secili[pazar] = kayitli_hisse

        st.markdown("**📊 Teknik Grafik & İndikatörler (Fiyat vs MA20)**")
        g_col1, g_col2 = st.columns([1.2, 3.8])
        with g_col1:
            hizli_ara = st.text_input(
                "Grafik Ara",
                placeholder="Hisse ara...",
                key=f"grafik_ara_{pazar}",
                label_visibility="collapsed"
            ).strip().upper()
            if hizli_ara:
                eslesen = next((s for s in secenekler if s.startswith(hizli_ara)), None)
                if eslesen and eslesen != kayitli_hisse:
                    st.session_state.grafik_secili[pazar] = eslesen
                    qp_yaz(f"grafik_{pazar}", eslesen)
                    kayitli_hisse = eslesen

        with g_col2:
            secili = st.radio(
                "Grafik Hisse",
                secenekler,
                index=secenekler.index(kayitli_hisse),
                horizontal=True,
                key=f"grafik_radio_{pazar}",
                label_visibility="collapsed"
            )
            if secili != st.session_state.grafik_secili.get(pazar):
                st.session_state.grafik_secili[pazar] = secili
                qp_yaz(f"grafik_{pazar}", secili)

        secili_veri = next((x for x in tum_hisseler if x["Hisse"] == secili), None)
        if secili_veri:
            simge = "$" if pazar == "ABD" else "₺"
            rsi_txt = f"{secili_veri['RSI']}" if secili_veri['RSI'] is not None else "-"
            if secili_veri["RSI"] is not None:
                if secili_veri["RSI"] >= 70:
                    rsi_txt += " (Aşırı Alım)"
                elif secili_veri["RSI"] <= 30:
                    rsi_txt += " (Aşırı Satım)"
                else:
                    rsi_txt += " (Normal)"
            ma20_txt = f"{simge}{secili_veri['MA20']:.2f}" if secili_veri["MA20"] else "-"
            ma50_txt = f"{simge}{secili_veri['MA50']:.2f}" if secili_veri["MA50"] else "-"
            ekstra = f" | Tavan: {secili_veri['Tavan']} / Taban: {secili_veri['Taban']}" if pazar == "BIST" else (f" (~{secili_veri['Anlik']*kur:.2f} ₺)" if kur else "")
            st.caption(f"**{secili}** • Anlık: **{simge}{secili_veri['Anlik']:.2f}** ({secili_veri['Degisim']:+.2f}%) | **RSI(14):** {rsi_txt} | **MA20:** {ma20_txt} | **MA50:** {ma50_txt}{ekstra}")
            grafik_ciz_vegalite(secili_veri["Seri"], secili_veri["MA20"], st.session_state.tema)

    # Kaldığı Yerden Devam Eden Sekmeler
    ozel_kodlar = set(st.session_state.ozel_liste.get(pazar, []))
    ozel_kayitlar = [x for x in tum_hisseler if x["Hisse"] in ozel_kodlar]

    sekme_haritasi = {
        "Yükselenler": f"🟢 Yükselenler ({len(yukselenler)})",
        "Düşenler": f"🔴 Düşenler ({len(dusenler)})",
        "Özel Liste": f"⭐ Özel Liste ({len(ozel_kayitlar)})"
    }

    if st.session_state.aktif_sekme not in ("Yükselenler", "Düşenler", "Özel Liste"):
        st.session_state.aktif_sekme = "Yükselenler"

    secilen_sekme = st.radio(
        "Liste Sekmesi",
        ["Yükselenler", "Düşenler", "Özel Liste"],
        index=["Yükselenler", "Düşenler", "Özel Liste"].index(st.session_state.aktif_sekme),
        format_func=lambda k: sekme_haritasi[k],
        horizontal=True,
        label_visibility="collapsed"
    )
    if secilen_sekme != st.session_state.aktif_sekme:
        st.session_state.aktif_sekme = secilen_sekme
        qp_yaz("sekme", secilen_sekme)

    if st.session_state.aktif_sekme == "Yükselenler":
        tablo_goster(yukselenler, pazar, "yukselenler")
    elif st.session_state.aktif_sekme == "Düşenler":
        tablo_goster(dusenler, pazar, "dusenler")
    else:
        tablo_goster(ozel_kayitlar, pazar, "ozel")

canli_panel()
