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

# URL Query Params üzerinden kalıcılık sağlama (Tarayıcı yenilense bile seçimleri korur)
qp = st.query_params

if "tema" not in st.session_state:
    qp_tema = qp.get("tema", "Gece")
    st.session_state.tema = qp_tema if qp_tema in ("Gece", "Gündüz") else "Gece"

if "aktif_pazar" not in st.session_state:
    qp_pazar = qp.get("pazar", "ABD")
    st.session_state.aktif_pazar = qp_pazar if qp_pazar in ("ABD", "BIST") else "ABD"

if "aktif_sekme" not in st.session_state:
    qp_sekme = qp.get("sekme", "Yükselenler")
    st.session_state.aktif_sekme = qp_sekme if qp_sekme in ("Yükselenler", "Düşenler", "Özel Liste") else "Yükselenler"
elif st.session_state.aktif_sekme not in ("Yükselenler", "Düşenler", "Özel Liste"):
    st.session_state.aktif_sekme = "Yükselenler"

if "secili_grafik_ABD" not in st.session_state:
    st.session_state.secili_grafik_ABD = qp.get("grafik_ABD", "")
if "secili_grafik_BIST" not in st.session_state:
    st.session_state.secili_grafik_BIST = qp.get("grafik_BIST", "")

if "ozel_ABD" not in st.session_state:
    qp_ozel_abd = qp.get("ozel_ABD", "")
    st.session_state.ozel_ABD = [x.strip().upper() for x in qp_ozel_abd.split(",") if x.strip()]
if "ozel_BIST" not in st.session_state:
    qp_ozel_bist = qp.get("ozel_BIST", "")
    st.session_state.ozel_BIST = [x.strip().upper() for x in qp_ozel_bist.split(",") if x.strip()]

if "abd_hisseler" not in st.session_state:
    st.session_state.abd_hisseler = list(dict.fromkeys(st.session_state.ozel_ABD + VARSAYILAN_ABD))
if "bist_hisseler" not in st.session_state:
    st.session_state.bist_hisseler = list(dict.fromkeys(st.session_state.ozel_BIST + VARSAYILAN_BIST))

if "alarm_esigi" not in st.session_state:
    st.session_state.alarm_esigi = 4.0
if "ses_aktif" not in st.session_state:
    st.session_state.ses_aktif = True
if "uyarilan_hisseler" not in st.session_state:
    st.session_state.uyarilan_hisseler = set()

def url_durumunu_guncelle():
    try:
        st.query_params["tema"] = st.session_state.tema
        st.query_params["pazar"] = st.session_state.aktif_pazar
        st.query_params["sekme"] = st.session_state.aktif_sekme
        if st.session_state.secili_grafik_ABD:
            st.query_params["grafik_ABD"] = st.session_state.secili_grafik_ABD
        if st.session_state.secili_grafik_BIST:
            st.query_params["grafik_BIST"] = st.session_state.secili_grafik_BIST
        if st.session_state.ozel_ABD:
            st.query_params["ozel_ABD"] = ",".join(st.session_state.ozel_ABD)
        elif "ozel_ABD" in st.query_params:
            del st.query_params["ozel_ABD"]
        if st.session_state.ozel_BIST:
            st.query_params["ozel_BIST"] = ",".join(st.session_state.ozel_BIST)
        elif "ozel_BIST" in st.query_params:
            del st.query_params["ozel_BIST"]
    except Exception:
        pass

def tema_css_uygula(tema):
    if tema == "Gece":
        bg = "#0b0f19"
        sec_bg = "#131a2a"
        ctrl_bg = "#1e293b"
        ctrl_hover = "#283548"
        txt = "#f8fafc"
        sub_txt = "#cbd5e1"
        border = "#334155"
        tablo_filtre = "filter: invert(0.92) hue-rotate(180deg) contrast(1.05);"
    else:
        bg = "#f8fafc"
        sec_bg = "#ffffff"
        ctrl_bg = "#e2e8f0"
        ctrl_hover = "#cbd5e1"
        txt = "#0f172a"
        sub_txt = "#475569"
        border = "#cbd5e1"
        tablo_filtre = ""

    st.markdown(
        f"""
        <style>
        .stApp, [data-testid="stAppViewContainer"], [data-testid="stHeader"] {{
            background-color: {bg} !important;
            color: {txt} !important;
        }}
        h1, h2, h3, p, span, label, div {{
            color: {txt};
        }}
        [data-testid="stMetric"], [data-testid="stExpander"] {{
            background-color: {sec_bg} !important;
            border: 1px solid {border} !important;
            border-radius: 10px !important;
            padding: 10px 14px !important;
        }}
        [data-testid="stMetricValue"] div {{
            color: {txt} !important;
        }}
        [data-testid="stMetricLabel"] p {{
            color: {sub_txt} !important;
        }}
        .durum-kutu {{
            background-color: {sec_bg};
            border: 1px solid {border};
            border-left: 4px solid #38bdf8;
            border-radius: 10px;
            padding: 14px 16px;
            color: {txt} !important;
            font-weight: 600;
            font-size: 0.95rem;
            min-height: 76px;
            display: flex;
            align-items: center;
        }}
        .stButton > button, .stDownloadButton > button, button[kind="secondary"], button[kind="primary"] {{
            background-color: {ctrl_bg} !important;
            color: {txt} !important;
            border: 1px solid {border} !important;
            border-radius: 8px !important;
        }}
        .stButton > button:hover, .stDownloadButton > button:hover {{
            background-color: {ctrl_hover} !important;
            border-color: #38bdf8 !important;
        }}
        .stButton > button p, .stDownloadButton > button p, .stButton > button span, .stDownloadButton > button span {{
            color: {txt} !important;
        }}
        div[data-baseweb="select"] > div, div[data-baseweb="input"] > div, input {{
            background-color: {ctrl_bg} !important;
            color: {txt} !important;
            border-color: {border} !important;
        }}
        div[data-baseweb="select"] span, div[data-baseweb="select"] div {{
            color: {txt} !important;
        }}
        div[data-baseweb="popover"], div[data-baseweb="popover"] > div, ul[role="listbox"], li[role="option"] {{
            background-color: {sec_bg} !important;
            color: {txt} !important;
        }}
        li[role="option"]:hover, li[aria-selected="true"] {{
            background-color: {ctrl_hover} !important;
            color: {txt} !important;
        }}
        [data-testid="stNumberInput"] button {{
            background-color: {ctrl_bg} !important;
            color: {txt} !important;
            border-color: {border} !important;
        }}
        [data-testid="stDataEditor"], [data-testid="stDataFrame"] {{
            {tablo_filtre}
            border-radius: 10px !important;
            overflow: hidden !important;
        }}
        </style>
        """,
        unsafe_allow_html=True
    )

def grafik_ciz_vegalite(seri, ma20_seri, tema):
    gece_mi = (tema == "Gece")
    bg_renk = "#131a2a" if gece_mi else "#ffffff"
    izgara_renk = "#263248" if gece_mi else "#e2e8f0"
    yazi_renk = "#cbd5e1" if gece_mi else "#334155"

    kayitlar = []
    for i, f in enumerate(seri):
        kayitlar.append({"Adim": i + 1, "Seri": "Fiyat", "Deger": f})
    if ma20_seri:
        for i, m in enumerate(ma20_seri):
            if m is not None:
                kayitlar.append({"Adim": i + 1, "Seri": "MA20", "Deger": m})

    tum_degerler = [k["Deger"] for k in kayitlar if k["Deger"] is not None]
    y_min = min(tum_degerler) * 0.995 if tum_degerler else 0
    y_max = max(tum_degerler) * 1.005 if tum_degerler else 100

    spec = {
        "background": bg_renk,
        "height": 230,
        "padding": {"top": 12, "left": 10, "right": 14, "bottom": 10},
        "data": {"values": kayitlar},
        "mark": {"type": "line", "strokeWidth": 2.4},
        "encoding": {
            "x": {
                "field": "Adim",
                "type": "quantitative",
                "title": None,
                "axis": {
                    "gridColor": izgara_renk,
                    "labelColor": yazi_renk,
                    "tickColor": izgara_renk,
                    "domainColor": izgara_renk
                }
            },
            "y": {
                "field": "Deger",
                "type": "quantitative",
                "title": None,
                "scale": {"domain": [y_min, y_max], "zero": False},
                "axis": {
                    "gridColor": izgara_renk,
                    "labelColor": yazi_renk,
                    "tickColor": izgara_renk,
                    "domainColor": izgara_renk
                }
            },
            "color": {
                "field": "Seri",
                "type": "nominal",
                "scale": {
                    "domain": ["Fiyat", "MA20"],
                    "range": ["#38bdf8", "#f59e0b"]
                },
                "legend": {
                    "orient": "bottom",
                    "title": None,
                    "labelColor": yazi_renk,
                    "symbolType": "stroke",
                    "symbolStrokeWidth": 3
                }
            }
        },
        "config": {
            "view": {"stroke": izgara_renk}
        }
    }
    st.vega_lite_chart(spec, use_container_width=True)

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

def rsi_hesapla(seri, periyot=14):
    if len(seri) < periyot + 1:
        return None
    farklar = [seri[i] - seri[i - 1] for i in range(1, len(seri))]
    kazanclar = [f if f > 0 else 0.0 for f in farklar]
    kayiplar = [-f if f < 0 else 0.0 for f in farklar]
    ort_kazanc = sum(kazanclar[:periyot]) / periyot
    ort_kayip = sum(kayiplar[:periyot]) / periyot
    for i in range(periyot, len(farklar)):
        ort_kazanc = (ort_kazanc * (periyot - 1) + kazanclar[i]) / periyot
        ort_kayip = (ort_kayip * (periyot - 1) + kayiplar[i]) / periyot
    if ort_kayip == 0:
        return 100.0
    rs = ort_kazanc / ort_kayip
    return round(100.0 - (100.0 / (1.0 + rs)), 1)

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

            g_liste = [float(x) for x in g_closes.tolist()]
            ma20 = round(sum(g_liste[-20:]) / len(g_liste[-20:]), 2) if len(g_liste) >= 5 else None
            ma50 = round(sum(g_liste[-50:]) / len(g_liste[-50:]), 2) if len(g_liste) >= 20 else None
            rsi_deger = rsi_hesapla(g_liste, 14)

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
                seri = [round(x, 2) for x in g_liste[-30:]]
                ma20_seri = [round(float(x), 2) for x in g_closes.rolling(20, min_periods=1).mean().tail(30).tolist()]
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
                "RSI": rsi_deger if rsi_deger is not None else 0.0,
                "MA20": ma20 if ma20 is not None else round(son_fiyat, 2),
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
            f'<c r="G{idx}" s="7"><v>{item["RSI"]}</v></c>'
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
    workbook = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Ozel_Liste" sheetId="1" r:id="rId1"/><sheet name="Yukselenler" sheetId="2" r:id="rId2"/><sheet name="Dusenler" sheetId="3" r:id="rId3"/></sheets></workbook>'
    styles = f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><numFmts count="4"><numFmt numFmtId="164" formatCode="{para_kodu}"/><numFmt numFmtId="165" formatCode="+0.00&quot;%&quot;;-0.00&quot;%&quot;;0.00&quot;%&quot;"/><numFmt numFmtId="166" formatCode="#,##0"/><numFmt numFmtId="167" formatCode="0.0"/></numFmts><fonts count="4"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font><font><b/><sz val="11"/><color rgb="FF007A33"/><name val="Calibri"/></font><font><b/><sz val="11"/><color rgb="FFC00000"/><name val="Calibri"/></font></fonts><fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FF1F4E78"/></patternFill></fill></fills><borders count="2"><border><left/><right/><top/><bottom/><diagonal/></border><border><left style="thin"><color rgb="FFD9D9D9"/></left><right style="thin"><color rgb="FFD9D9D9"/></right><top style="thin"><color rgb="FFD9D9D9"/></top><bottom style="thin"><color rgb="FFD9D9D9"/></bottom></border></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs><cellXfs count="8"><xf numFmtId="0" fontId="0" fillId="0" borderId="1" applyBorder="1"/><xf numFmtId="0" fontId="1" fillId="2" borderId="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center"/></xf><xf numFmtId="164" fontId="0" fillId="0" borderId="1" applyNumberFormat="1" applyBorder="1"/><xf numFmtId="165" fontId="2" fillId="0" borderId="1" applyNumberFormat="1" applyFont="1" applyBorder="1"/><xf numFmtId="165" fontId="3" fillId="0" borderId="1" applyNumberFormat="1" applyFont="1" applyBorder="1"/><xf numFmtId="166" fontId="0" fillId="0" borderId="1" applyNumberFormat="1" applyBorder="1"/><xf numFmtId="0" fontId="0" fillId="0" borderId="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center"/></xf><xf numFmtId="167" fontId="0" fillId="0" borderId="1" applyNumberFormat="1" applyBorder="1"/></cellXfs></styleSheet>'

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("xl/_rels/workbook.xml.rels", wb_rels)
        zf.writestr("xl/workbook.xml", workbook)
        zf.writestr("xl/styles.xml", styles)
        zf.writestr("xl/worksheets/sheet1.xml", excel_sayfa_xml(ozel_kayitlar))
        zf.writestr("xl/worksheets/sheet2.xml", excel_sayfa_xml(yukselenler))
        zf.writestr("xl/worksheets/sheet3.xml", excel_sayfa_xml(dusenler))
    return buf.getvalue()

def yildiz_degisimi_isle(editor_key, mevcut_df, ozel_anahtar):
    degisiklikler = st.session_state.get(editor_key, {}).get("edited_rows", {})
    if not degisiklikler:
        return
    ozel_set = set(st.session_state[ozel_anahtar])
    for row_idx_str, degisen_sutunlar in degisiklikler.items():
        if "⭐" in degisen_sutunlar:
            row_idx = int(row_idx_str)
            if 0 <= row_idx < len(mevcut_df):
                hisse_kodu = mevcut_df.iloc[row_idx]["Hisse"]
                if degisen_sutunlar["⭐"]:
                    ozel_set.add(hisse_kodu)
                else:
                    ozel_set.discard(hisse_kodu)
    st.session_state[ozel_anahtar] = list(ozel_set)
    url_durumunu_guncelle()

tema_css_uygula(st.session_state.tema)

# --- ÜST BAŞLIK, TEMA SEÇİCİ VE EXCEL İNDİRME ---
ust_c1, ust_c2, ust_c3 = st.columns([2.1, 1.1, 0.9])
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
        url_durumunu_guncelle()
        st.rerun()

excel_buton_alani = ust_c3.empty()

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
        url_durumunu_guncelle()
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

    c_ekle1, c_ekle2, c_ekle3, c_ekle4 = st.columns([2.2, 0.9, 0.9, 1.2])
    with c_ekle1:
        girilen_kod = st.text_input("Hisse Kodu", placeholder="Örn: THYAO veya NVDA", label_visibility="collapsed").strip().upper().replace(".IS", "")
    with c_ekle2:
        if st.button("Ekle", use_container_width=True) and girilen_kod:
            if girilen_kod not in st.session_state[anahtar]:
                st.session_state[anahtar].insert(0, girilen_kod)
            if girilen_kod not in st.session_state[ozel_anahtar]:
                st.session_state[ozel_anahtar].insert(0, girilen_kod)
            url_durumunu_guncelle()
            st.rerun()
    with c_ekle3:
        if st.button("Çıkar", use_container_width=True) and girilen_kod:
            if girilen_kod in st.session_state[anahtar]:
                st.session_state[anahtar].remove(girilen_kod)
            if girilen_kod in st.session_state[ozel_anahtar]:
                st.session_state[ozel_anahtar].remove(girilen_kod)
            url_durumunu_guncelle()
            st.rerun()
    with c_ekle4:
        if st.button("⭐ Listeyi Temizle", use_container_width=True):
            st.session_state[ozel_anahtar] = []
            url_durumunu_guncelle()
            st.rerun()

run_every = 20 if otomatik_yenile else None

@st.fragment(run_every=run_every)
def canli_panel():
    pazar = st.session_state.aktif_pazar
    esik = st.session_state.alarm_esigi
    ozel_anahtar = "ozel_ABD" if pazar == "ABD" else "ozel_BIST"
    grafik_anahtar = "secili_grafik_ABD" if pazar == "ABD" else "secili_grafik_BIST"
    ana_liste = st.session_state["abd_hisseler"] if pazar == "ABD" else st.session_state["bist_hisseler"]
    ozel_liste = st.session_state[ozel_anahtar]

    birlesik_tuple = tuple(dict.fromkeys(ozel_liste + ana_liste))

    tr_saat, ny_saat, durum_metni = piyasa_durumu_getir(pazar)
    kur = dolar_tl_cek()

    m1, m2, m3 = st.columns(3)
    m1.metric("USD / TRY", f"{kur:.4f} ₺" if kur else "--.--")
    m2.metric("TR / NY Saat", f"{tr_saat.strftime('%H:%M')} | {ny_saat.strftime('%H:%M')}")
    m3.markdown(f'<div class="durum-kutu">{durum_metni}</div>', unsafe_allow_html=True)

    yukselenler, dusenler = tum_hisseleri_tara(birlesik_tuple, pazar, esik)
    tum_hisseler = yukselenler + dusenler
    ozel_kayitlar = [x for x in tum_hisseler if x["Hisse"] in ozel_liste]

    if tum_hisseler:
        zaman = datetime.datetime.now().strftime("%Y%m%d_%H%M")
        excel_data = excel_bayt_olustur(yukselenler, dusenler, ozel_kayitlar, pazar)
        excel_buton_alani.download_button(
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

    # Teknik Grafik & İndikatörler (Kullanıcı seçimini kalıcı olarak korur)
    if tum_hisseler:
        secenekler = [x["Hisse"] for x in tum_hisseler]
        kayitli_secim = st.session_state.get(grafik_anahtar, "")
        varsayilan_indeks = secenekler.index(kayitli_secim) if kayitli_secim in secenekler else 0

        secili = st.selectbox(
            "📊 Teknik Grafik & İndikatörler (Fiyat vs MA20)",
            secenekler,
            index=varsayilan_indeks
        )
        if secili != st.session_state.get(grafik_anahtar, ""):
            st.session_state[grafik_anahtar] = secili
            url_durumunu_guncelle()

        secili_veri = next((x for x in tum_hisseler if x["Hisse"] == secili), None)
        if secili_veri:
            simge = "$" if pazar == "ABD" else "₺"
            rsi_val = secili_veri["RSI"]
            rsi_etiket = "Aşırı Alım" if rsi_val >= 70 else ("Aşırı Satım" if rsi_val <= 30 else "Normal")
            ma50_metin = f" | MA50: {simge}{secili_veri['MA50']:.2f}" if secili_veri["MA50"] else ""
            ekstra = f" | Tavan: {secili_veri['Tavan']} / Taban: {secili_veri['Taban']}" if pazar == "BIST" else (f" (~{secili_veri['Anlik']*kur:.2f} ₺)" if kur else "")
            st.caption(
                f"**{secili}** • Anlık: **{simge}{secili_veri['Anlik']:.2f}** ({secili_veri['Degisim']:+.2f}%) | "
                f"**RSI(14):** {rsi_val} ({rsi_etiket}) | **MA20:** {simge}{secili_veri['MA20']:.2f}{ma50_metin}{ekstra}"
            )
            grafik_ciz_vegalite(secili_veri["Seri"], secili_veri["MA20_Seri"], st.session_state.tema)

    # Durum Korumalı Sekme Seçimi
    sekme_etiketleri = {
        "Yükselenler": f"🟢 Yükselenler ({len(yukselenler)})",
        "Düşenler": f"🔴 Düşenler ({len(dusenler)})",
        "Özel Liste": f"⭐ Özel Liste ({len(ozel_kayitlar)})"
    }
    secilen_sekme = st.radio(
        "Görünüm",
        ["Yükselenler", "Düşenler", "Özel Liste"],
        index=["Yükselenler", "Düşenler", "Özel Liste"].index(st.session_state.aktif_sekme),
        format_func=lambda k: sekme_etiketleri[k],
        horizontal=True,
        label_visibility="collapsed"
    )
    if secilen_sekme != st.session_state.aktif_sekme:
        st.session_state.aktif_sekme = secilen_sekme
        url_durumunu_guncelle()

    gosterilecek_sutunlar = ["⭐", "Hisse", "Anlik", "Degisim", "RSI", "MA20", "Onceki", "Yuksek", "Dusuk", "Hacim", "Yon"]
    sutun_ayarlari = {
        "⭐": st.column_config.CheckboxColumn("⭐", help="Özel listeye ekle/çıkar", default=False, width="small"),
        "Hisse": st.column_config.TextColumn("Hisse", disabled=True),
        "Anlik": st.column_config.NumberColumn("Anlık", disabled=True),
        "Degisim": st.column_config.NumberColumn("Değişim %", format="%.2f%%", disabled=True),
        "RSI": st.column_config.NumberColumn("RSI(14)", format="%.1f", disabled=True),
        "MA20": st.column_config.NumberColumn("MA20", disabled=True),
        "Onceki": st.column_config.NumberColumn("Önceki", disabled=True),
        "Yuksek": st.column_config.NumberColumn("Yüksek", disabled=True),
        "Dusuk": st.column_config.NumberColumn("Düşük", disabled=True),
        "Hacim": st.column_config.NumberColumn("Hacim", disabled=True),
        "Yon": st.column_config.TextColumn("Durum / Yön", disabled=True)
    }

    def tablo_goster(kayit_listesi, benzersiz_anahtar):
        if not kayit_listesi:
            st.info("Bu listede hisse bulunamadı.")
            return
        df = pd.DataFrame(kayit_listesi)
        df.insert(0, "⭐", df["Hisse"].isin(st.session_state[ozel_anahtar]))
        df_gorunum = df[gosterilecek_sutunlar]
        st.data_editor(
            df_gorunum,
            key=benzersiz_anahtar,
            column_config=sutun_ayarlari,
            use_container_width=True,
            hide_index=True,
            on_change=yildiz_degisimi_isle,
            args=(benzersiz_anahtar, df_gorunum, ozel_anahtar)
        )

    if st.session_state.aktif_sekme == "Yükselenler":
        tablo_goster(yukselenler, f"ed_yuk_{pazar}")
    elif st.session_state.aktif_sekme == "Düşenler":
        tablo_goster(dusenler, f"ed_dus_{pazar}")
    else:
        tablo_goster(ozel_kayitlar, f"ed_ozel_{pazar}")

canli_panel()
