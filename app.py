import urllib.request
import urllib.parse
import json
import io
import datetime
import zipfile
import xml.sax.saxutils as saxutils
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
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
if "alarm_esigi" not in st.session_state:
    st.session_state.alarm_esigi = 4.0
if "ses_aktif" not in st.session_state:
    st.session_state.ses_aktif = True
if "aktif_pazar" not in st.session_state:
    st.session_state.aktif_pazar = "ABD"
if "uyarilan_hisseler" not in st.session_state:
    st.session_state.uyarilan_hisseler = set()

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

@st.cache_data(ttl=15)
def dolar_tl_cek():
    url = "https://yahoo.com"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=6) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        result = data.get("chart", {}).get("result", [])
        if result:
            fiyat = result[0].get("meta", {}).get("regularMarketPrice")
            if fiyat:
                return round(float(fiyat), 4)
    except Exception:
        pass
    return None

def tek_hisse_cek(param):
    sembol, pazar, alarm_esigi = param
    yahoo_sembol = f"{sembol}.IS" if (pazar == "BIST" and not sembol.endswith(".IS")) else sembol
    include_pre = "false" if pazar == "BIST" else "true"
    interval = "5m" if pazar == "BIST" else "1m"
    encoded = urllib.parse.quote(yahoo_sembol)
    url = f"https://yahoo.com{encoded}?interval={interval}&range=1d&includePrePost={include_pre}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=7) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        result = data.get("chart", {}).get("result", [])
        if not result:
            return None
        meta = result[0].get("meta", {})
        onceki = meta.get("chartPreviousClose") or meta.get("previousClose")
        son_fiyat = meta.get("regularMarketPrice")

        indicators = result[0].get("indicators", {}).get("quote", [{}])[0]
        closes = [c for c in (indicators.get("close") or []) if c is not None]
        highs = [h for h in (indicators.get("high") or []) if h is not None]
        lows = [l for l in (indicators.get("low") or []) if l is not None]
        volumes = [v for v in (indicators.get("volume") or []) if v is not None]

        if closes:
            son_fiyat = closes[-1]

        if pazar == "ABD":
            pre_p = meta.get("preMarketPrice")
            post_p = meta.get("postMarketPrice")
            state = meta.get("marketState", "")
            if state == "PRE" and pre_p:
                son_fiyat = pre_p
            elif state in ("POST", "POSTPOST", "CLOSED") and post_p and not closes:
                son_fiyat = post_p

        gun_yuksek = max(highs) if highs else (meta.get("regularMarketDayHigh") or son_fiyat)
        gun_dusuk = min(lows) if lows else (meta.get("regularMarketDayLow") or son_fiyat)
        toplam_hacim = int(sum(volumes)) if volumes else int(meta.get("regularMarketVolume") or 0)

        if not onceki or not son_fiyat or onceki == 0:
            return None

        onceki = float(onceki)
        son_fiyat = float(son_fiyat)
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
