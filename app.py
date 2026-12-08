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
if "aktif_sekme" not in st.session_state or st.session_state.aktif_sekme not in ("Yükselenler", "Düşenler", "Özel Liste"):
    qp_sekme = qp.get("sekme", "Yükselenler")
    st.session_state.aktif_sekme = qp_sekme if qp_sekme in ("Yükselenler", "Düşenler", "Özel Liste") else "Yükselenler"
if "abd_hisseler" not in st.session_state:
    st.session_state.abd_hisseler = list(VARSAYILAN_ABD)
if "bist_hisseler" not in st.session_state:
    st.session_state.bist_hisseler = list(VARSAYILAN_BIST)
if "ozel_liste" not in st.session_state or not isinstance(st.session_state.ozel_liste, dict):
    st.session_state.ozel_liste = {"ABD": qp_liste_al("ozel_ABD"), "BIST": qp_liste_al("ozel_BIST")}
st.session_state.ozel_liste.setdefault("ABD", [])
st.session_state.ozel_liste.setdefault("BIST", [])

if "grafik_secili" not in st.session_state or not isinstance(st.session_state.grafik_secili, dict):
    st.session_state.grafik_secili = {
        "ABD": qp.get("grafik_ABD", ""),
        "BIST": qp.get("grafik_BIST", "")
    }
st.session_state.grafik_secili.setdefault("ABD", "")
st.session_state.grafik_secili.setdefault("BIST", "")

if "alarm_esigi" not in st.session_state:
    st.session_state.alarm_esigi = 4.0
if "ses_aktif" not in st.session_state:
    st.session_state.ses_aktif = True
if "uyarilan_hisseler" not in st.session_state:
    st.session_state.uyarilan_hisseler = set()

def duruma_gore_url_guncelle():
    st.query_params["tema"] = st.session_state.tema
    st.query_params["pazar"] = st.session_state.aktif_pazar
    st.query_params["sekme"] = st.session_state.aktif_sekme
    st.query_params["ozel_ABD"] = ",".join(st.session_state.ozel_liste.get("ABD", []))
    st.query_params["ozel_BIST"] = ",".join(st.session_state.ozel_liste.get("BIST", []))
    if st.session_state.grafik_secili.get("ABD"):
        st.query_params["grafik_ABD"] = st.session_state.grafik_secili["ABD"]
    if st.session_state.grafik_secili.get("BIST"):
        st.query_params["grafik_BIST"] = st.session_state.grafik_secili["BIST"]

def tema_css_uygula(tema):
    if tema == "Gece":
        st.markdown(
            """
            <style>
            html, body, [data-testid="stAppViewContainer"], .stApp, [data-testid="stHeader"] {
                background-color: #0b0f19 !important;
                color: #f1f5f9 !important;
            }
            [data-testid="stMarkdownContainer"] p,
            [data-testid="stMarkdownContainer"] span,
            [data-testid="stMarkdownContainer"] h1,
            [data-testid="stMarkdownContainer"] h2,
            [data-testid="stMarkdownContainer"] h3,
            [data-testid="stCaptionContainer"],
            label, .stRadio label, .stCheckbox label {
                color: #f1f5f9 !important;
            }
            [data-testid="stMetricValue"] {
                color: #38bdf8 !important;
            }
            [data-testid="stMetricLabel"] {
                color: #94a3b8 !important;
            }
            .stButton > button, .stDownloadButton > button, button[kind="secondary"], button[kind="primary"] {
                background-color: #1e293b !important;
                color: #f8fafc !important;
                border: 1px solid #475569 !important;
            }
            .stButton > button:hover, .stDownloadButton > button:hover {
                background-color: #334155 !important;
                border-color: #38bdf8 !important;
            }
            div[data-testid="stExpander"] {
                background-color: #131a2a !important;
                border: 1px solid #334155 !important;
                border-radius: 8px !important;
            }
            div[data-testid="stExpander"] summary, div[data-testid="stExpander"] summary * {
                color: #f8fafc !important;
            }
            input, textarea, div[data-baseweb="input"] > div, div[data-baseweb="base-input"] {
                background-color: #1e293b !important;
                color: #f8fafc !important;
                border-color: #475569 !important;
                -webkit-text-fill-color: #f8fafc !important;
            }
            [data-testid="stNumberInputStepDown"], [data-testid="stNumberInputStepUp"] {
                background-color: #1e293b !important;
                color: #f8fafc !important;
                border-color: #475569 !important;
            }
            /* KOYU TABLO (st.data_editor & st.dataframe canvas katmani) */
            [data-testid="stDataEditor"], [data-testid="stDataFrame"] {
                background-color: #131a2a !important;
                border: 1px solid #334155 !important;
                border-radius: 8px !important;
                overflow: hidden !important;
            }
            [data-testid="stDataEditor"] canvas, [data-testid="stDataFrame"] canvas {
                filter: invert(0.91) hue-rotate(180deg) contrast(1.06) !important;
            }
            .durum-kutu {
                background-color: #172554;
                color: #e0f2fe;
                border: 1px solid #1d4ed8;
                border-radius: 8px;
                padding: 12px 14px;
                font-size: 14px;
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
            html, body, [data-testid="stAppViewContainer"], .stApp, [data-testid="stHeader"] {
                background-color: #ffffff !important;
                color: #0f172a !important;
            }
            [data-testid="stMarkdownContainer"] p,
            [data-testid="stMarkdownContainer"] span,
            [data-testid="stMarkdownContainer"] h1,
            [data-testid="stMarkdownContainer"] h2,
            [data-testid="stMarkdownContainer"] h3,
            [data-testid="stCaptionContainer"],
            label, .stRadio label, .stCheckbox label {
                color: #0f172a !important;
            }
            [data-testid="stMetricValue"] {
                color: #0369a1 !important;
            }
            .stButton > button, .stDownloadButton > button {
                background-color: #f1f5f9 !important;
                color: #0f172a !important;
                border: 1px solid #cbd5e1 !important;
            }
            .stButton > button:hover, .stDownloadButton > button:hover {
                background-color: #e2e8f0 !important;
            }
            div[data-testid="stExpander"] {
                background-color: #f8fafc !important;
                border: 1px solid #cbd5e1 !important;
                border-radius: 8px !important;
            }
            input, textarea, div[data-baseweb="input"] > div {
                background-color: #ffffff !important;
                color: #0f172a !important;
                border-color: #cbd5e1 !important;
                -webkit-text-fill-color: #0f172a !important;
            }
            [data-testid="stDataEditor"], [data-testid="stDataFrame"] {
                background-color: #ffffff !important;
                border: 1px solid #cbd5e1 !important;
                border-radius: 8px !important;
            }
            .durum-kutu {
                background-color: #eff6ff;
                color: #1e3a8a;
                border: 1px solid #93c5fd;
                border-radius: 8px;
                padding: 12px 14px;
                font-size: 14px;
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

def rsi_hesapla(seri, periyot=14):
    if len(seri) < periyot + 1:
        return None
    fark = seri.diff()
    kazanc = fark.clip(lower=0)
    kayip = -fark.clip(upper=0)
    ort_kazanc = kazanc.ewm(alpha=1 / periyot, min_periods=periyot, adjust=False).mean()
    ort_kayip = kayip.ewm(alpha=1 / periyot, min_periods=periyot, adjust=False).mean()
    rs = ort_kazanc / ort_kayip.replace(0, float("nan"))
    rsi_serisi = 100 - (100 / (1 + rs))
    son_rsi = rsi_serisi.iloc[-1]
    if pd.isna(son_rsi):
        return 100.0 if ort_kayip.iloc[-1] == 0 else None
    return round(float(son_rsi), 1)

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
                ma20_seri = [round(float(x), 2) for x in s_closes.rolling(20, min_periods=1).mean().tail(70).tolist()]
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
                ma20_seri = [round(float(x), 2) for x in g_closes.rolling(20, min_periods=1).mean().tail(30).tolist()]
                gun_yuksek = float(df_g["High"].dropna().iloc[-1])
                gun_dusuk = float(df_g["Low"].dropna().iloc[-1])
                toplam_hacim = int(df_g["Volume"].dropna().iloc[-1])

            if onceki == 0:
                continue

            g_tam = pd.concat([g_closes, pd.Series([son_fiyat])])
            rsi_val = rsi_hesapla(g_tam, 14)
            ma20_val = round(float(g_tam.tail(20).mean()), 2)
            ma50_val = round(float(g_tam.tail(50).mean()), 2) if len(g_tam) >= 25 else ma20_val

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
                "MA20": ma20_val,
                "MA50": ma50_val,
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

def grafik_ciz_vegalite(seri, ma20_seri, tema):
    n = min(len(seri), len(ma20_seri))
    veri = []
    for i in range(n):
        veri.append({"Zaman": i + 1, "Tür": "Fiyat", "Değer": seri[i]})
        veri.append({"Zaman": i + 1, "Tür": "MA20", "Değer": ma20_seri[i]})

    gece_mi = (tema == "Gece")
    arka_plan = "#131a2a" if gece_mi else "#ffffff"
    izgara = "#263248" if gece_mi else "#e2e8f0"
    metin = "#cbd5e1" if gece_mi else "#334155"

    spec = {
        "background": arka_plan,
        "height": 230,
        "padding": {"left": 10, "right": 10, "top": 10, "bottom": 10},
        "mark": {"type": "line", "strokeWidth": 2.4},
        "encoding": {
            "x": {
                "field": "Zaman",
                "type": "quantitative",
                "title": None,
                "axis": {"gridColor": izgara, "domainColor": izgara, "tickColor": izgara, "labelColor": metin}
            },
            "y": {
                "field": "Değer",
                "type": "quantitative",
                "title": None,
                "scale": {"zero": False},
                "axis": {"gridColor": izgara, "domainColor": izgara, "tickColor": izgara, "labelColor": metin}
            },
            "color": {
                "field": "Tür",
                "type": "nominal",
                "scale": {"domain": ["Fiyat", "MA20"], "range": ["#38bdf8", "#f59e0b"]},
                "legend": {"orient": "bottom", "title": None, "labelColor": metin}
            }
        },
        "config": {
            "view": {"stroke": izgara}
        }
    }
    st.vega_lite_chart(pd.DataFrame(veri), spec, use_container_width=True)

def excel_sayfa_xml(kayitlar):
    basliklar = ["Hisse", "Onceki Kapanis", "Anlik Fiyat", "Gun Yuksek", "Gun Dusuk", "Degisim %", "RSI (14)", "MA20", "Hacim", "Durum / Yon"]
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
            f'<c r="G{idx}" s="5"><v>{item["RSI"]}</v></c>'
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

def excel_bayt_olustur(yukselenler, dusenler, ozel_kayitlar, pazar="ABD"):
    para_kodu = "$#,##0.00" if pazar == "ABD" else "[$TL-tr-TR] #,##0.00"
    content_types = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/worksheets/sheet2.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/worksheets/sheet3.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>'
    rels = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>'
    wb_rels = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet2.xml"/><Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet3.xml"/><Relationship Id="rId4" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>'
    workbook = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Yukselenler" sheetId="1" r:id="rId1"/><sheet name="Dusenler" sheetId="2" r:id="rId2"/><sheet name="Ozel_Liste" sheetId="3" r:id="rId3"/></sheets></workbook>'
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
        zf.writestr("xl/worksheets/sheet3.xml", excel_sayfa_xml(ozel_kayitlar))
    return buf.getvalue()

# --- ÜST BAŞLIK, TEMA SEÇİCİ VE EXCEL İNDİRME ---
pazar_aktif = st.session_state.aktif_pazar
esik_aktif = st.session_state.alarm_esigi
liste_aktif = tuple(st.session_state["abd_hisseler"] if pazar_aktif == "ABD" else st.session_state["bist_hisseler"])
yukselenler_ust, dusenler_ust = tum_hisseleri_tara(liste_aktif, pazar_aktif, esik_aktif)
ozel_set_ust = set(st.session_state.ozel_liste.get(pazar_aktif, []))
ozel_kayitlar_ust = [x for x in (yukselenler_ust + dusenler_ust) if x["Hisse"] in ozel_set_ust]

ust_c1, ust_c2, ust_c3 = st.columns([2.1, 1.1, 1.0])
with ust_c1:
    st.title("📈 Borsa Radar Pro")
with ust_c2:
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
        duruma_gore_url_guncelle()
        st.rerun()

with ust_c3:
    zaman_damgasi = datetime.datetime.now().strftime("%Y%m%d_%H%M")
    excel_veri = excel_bayt_olustur(yukselenler_ust, dusenler_ust, ozel_kayitlar_ust, pazar_aktif)
    st.download_button(
        label="📥 Excel İndir",
        data=excel_veri,
        file_name=f"{pazar_aktif}_Radar_{zaman_damgasi}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        use_container_width=True
    )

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

with st.expander("➕ Hisse Ekle / Çıkar & ⭐ Özel Liste Yönetimi"):
    c_ekle1, c_ekle2, c_ekle3, c_ekle4 = st.columns([2, 1, 1, 1.2])
    anahtar = "abd_hisseler" if pazar_secim == "ABD" else "bist_hisseler"
    with c_ekle1:
        girilen_kod = st.text_input("Hisse Kodu", placeholder="Örn: THYAO veya NVDA", label_visibility="collapsed").strip().upper().replace(".IS", "")
    with c_ekle2:
        if st.button("Listeye Ekle", use_container_width=True) and girilen_kod:
            if girilen_kod not in st.session_state[anahtar]:
                st.session_state[anahtar].insert(0, girilen_kod)
            st.session_state.grafik_secili[pazar_secim] = girilen_kod
            duruma_gore_url_guncelle()
            st.rerun()
    with c_ekle3:
        if st.button("Listeden Çıkar", use_container_width=True) and girilen_kod:
            if girilen_kod in st.session_state[anahtar]:
                st.session_state[anahtar].remove(girilen_kod)
            if girilen_kod in st.session_state.ozel_liste.get(pazar_secim, []):
                st.session_state.ozel_liste[pazar_secim].remove(girilen_kod)
            duruma_gore_url_guncelle()
            st.rerun()
    with c_ekle4:
        if st.button("⭐ Özele Ekle", use_container_width=True) and girilen_kod:
            if girilen_kod not in st.session_state[anahtar]:
                st.session_state[anahtar].insert(0, girilen_kod)
            if girilen_kod not in st.session_state.ozel_liste.get(pazar_secim, []):
                st.session_state.ozel_liste[pazar_secim].append(girilen_kod)
            st.session_state.grafik_secili[pazar_secim] = girilen_kod
            duruma_gore_url_guncelle()
            st.rerun()

    st.caption(f"Mevcut Özel Liste ({pazar_secim}): " + (", ".join(st.session_state.ozel_liste.get(pazar_secim, [])) or "Henüz hisse seçilmedi (tablodan ⭐ işaretleyebilirsiniz)"))

run_every = 20 if otomatik_yenile else None

def tablo_render_ve_yildiz_guncelle(kayitlar, pazar, tab_key):
    if not kayitlar:
        st.write("Bu listede hisse bulunamadı.")
        return

    ozel_set = set(st.session_state.ozel_liste.get(pazar, []))
    satirlar = []
    for x in kayitlar:
        satirlar.append({
            "⭐": x["Hisse"] in ozel_set,
            "Hisse": x["Hisse"],
            "Anlik": x["Anlik"],
            "Degisim": x["Degisim"],
            "RSI": x["RSI"],
            "MA20": x["MA20"],
            "Onceki": x["Onceki"],
            "Yuksek": x["Yuksek"],
            "Dusuk": x["Dusuk"],
            "Hacim": x["Hacim"],
            "Yon": x["Yon"]
        })

    df_tablo = pd.DataFrame(satirlar)
    duzenlenen = st.data_editor(
        df_tablo,
        key=f"editor_{pazar}_{tab_key}",
        use_container_width=True,
        hide_index=True,
        disabled=["Hisse", "Anlik", "Degisim", "RSI", "MA20", "Onceki", "Yuksek", "Dusuk", "Hacim", "Yon"],
        column_config={
            "⭐": st.column_config.CheckboxColumn("⭐", help="Özel listeye ekle / çıkar", width="small"),
            "Degisim": st.column_config.NumberColumn("Değişim %", format="%.2f%%"),
            "RSI": st.column_config.NumberColumn("RSI(14)", format="%.1f")
        }
    )

    degisiklik_var = False
    for idx, row in duzenlenen.iterrows():
        kod = row["Hisse"]
        secili_mi = bool(row["⭐"])
        if secili_mi and kod not in ozel_set:
            st.session_state.ozel_liste[pazar].append(kod)
            degisiklik_var = True
        elif not secili_mi and kod in ozel_set:
            st.session_state.ozel_liste[pazar].remove(kod)
            degisiklik_var = True

    if degisiklik_var:
        duruma_gore_url_guncelle()
        st.rerun()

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
    m3.markdown(f'<div class="durum-kutu">ℹ️ {durum_metni}</div>', unsafe_allow_html=True)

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
    if tum_hisseler:
        secenekler = [x["Hisse"] for x in tum_hisseler]
        kayitli_kod = st.session_state.grafik_secili.get(pazar, "")
        if kayitli_kod not in secenekler:
            kayitli_kod = secenekler[0]
            st.session_state.grafik_secili[pazar] = kayitli_kod

        st.markdown("**📊 Teknik Grafik & İndikatörler (Fiyat vs MA20)**")
        g_c1, g_c2 = st.columns([2.2, 1.0])
        with g_c1:
            secilen_grafik = st.radio(
                "Grafik Hissesi",
                secenekler[:15] if kayitli_kod in secenekler[:15] else ([kayitli_kod] + secenekler[:14]),
                index=(secenekler[:15].index(kayitli_kod) if kayitli_kod in secenekler[:15] else 0),
                horizontal=True,
                label_visibility="collapsed"
            )
            if secilen_grafik != kayitli_kod:
                st.session_state.grafik_secili[pazar] = secilen_grafik
                duruma_gore_url_guncelle()
                st.rerun()

        with g_c2:
            hizli_ara = st.text_input("Grafikte Ara", placeholder="Hisse kodu yaz (örn: NVDA)", label_visibility="collapsed").strip().upper().replace(".IS", "")
            if hizli_ara and hizli_ara in secenekler and hizli_ara != st.session_state.grafik_secili.get(pazar):
                st.session_state.grafik_secili[pazar] = hizli_ara
                duruma_gore_url_guncelle()
                st.rerun()

        secili = st.session_state.grafik_secili.get(pazar, secenekler[0])
        secili_veri = next((x for x in tum_hisseler if x["Hisse"] == secili), None)
        if secili_veri:
            simge = "$" if pazar == "ABD" else "₺"
            rsi_durum = "Aşırı Alım" if secili_veri["RSI"] >= 70 else ("Aşırı Satım" if secili_veri["RSI"] <= 30 else "Normal")
            ekstra = f" | Tavan: {secili_veri['Tavan']} / Taban: {secili_veri['Taban']}" if pazar == "BIST" else (f" (~{secili_veri['Anlik']*kur:.2f} ₺)" if kur else "")
            st.caption(
                f"**{secili}** • Anlık: **{simge}{secili_veri['Anlik']:.2f}** ({secili_veri['Degisim']:+.2f}%) | "
                f"RSI(14): **{secili_veri['RSI']}** ({rsi_durum}) | MA20: **{simge}{secili_veri['MA20']:.2f}** | MA50: **{simge}{secili_veri['MA50']:.2f}**{ekstra}"
            )
            grafik_ciz_vegalite(secili_veri["Seri"], secili_veri["MA20_Seri"], st.session_state.tema)

    ozel_set = set(st.session_state.ozel_liste.get(pazar, []))
    ozel_kayitlar = [x for x in tum_hisseler if x["Hisse"] in ozel_set]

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
        duruma_gore_url_guncelle()
        st.rerun()

    if st.session_state.aktif_sekme == "Yükselenler":
        tablo_render_ve_yildiz_guncelle(yukselenler, pazar, "yukselen")
    elif st.session_state.aktif_sekme == "Düşenler":
        tablo_render_ve_yildiz_guncelle(dusenler, pazar, "dusen")
    else:
        tablo_render_ve_yildiz_guncelle(ozel_kayitlar, pazar, "ozel")

canli_panel()
