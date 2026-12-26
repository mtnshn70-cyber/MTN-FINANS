import datetime
import os
import sys
import traceback
import urllib.parse
import webbrowser
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import requests
from bs4 import BeautifulSoup
import yfinance as yf

# Windows CMD karakter hatasini onle
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

ANAHTAR_KELIMELER = [
    "ihale", "sözleşme", "yeni iş", "geri alım", "temettü",
    "kar payı", "kâr payı", "vbts", "tedbir", "bedelsiz",
    "kapasite", "satın al", "anlaşma", "patent", "onay"
]

PANEL_LINK = "https://mtnshn70-cyber.github.io/MTN-FINANS/"
GRAFIK_KLASORU = os.path.abspath("mtn_grafikler")
os.makedirs(GRAFIK_KLASORU, exist_ok=True)


def temiz_df(df):
    if df is None or df.empty:
        return pd.DataFrame()
    if isinstance(df.columns, pd.MultiIndex):
        df = df.copy()
        df.columns = df.columns.get_level_values(0)
    gerekli = ["Open", "High", "Low", "Close", "Volume"]
    if not all(c in df.columns for c in gerekli):
        return pd.DataFrame()
    return df[gerekli].dropna()


def bist100_barometre():
    try:
        raw = yf.download("XU100.IS", period="3mo", interval="1d", progress=False)
        df = temiz_df(raw)
        if len(df) < 22:
            return {"fiyat": 0, "degisim": 0, "durum": "Veri Alınamadı", "renk": "#94a3b8"}

        son = float(df["Close"].iloc[-1])
        onceki = float(df["Close"].iloc[-2])
        ema13 = float(df["Close"].ewm(span=13, adjust=False).mean().iloc[-1])
        sma20 = float(df["Close"].tail(20).mean())
        degisim = ((son - onceki) / onceki) * 100

        if son > sma20 and son > ema13 and degisim >= 0:
            durum, renk = "Risk İştahı Açık (EMA13 & SMA20 Üstü)", "#4ade80"
        elif son > sma20:
            durum, renk = "Yükselişte Düzeltme (SMA20 Üstü)", "#facc15"
        else:
            durum, renk = "Temkinli Ol (SMA20 Altı)", "#f87171"

        return {"fiyat": round(son, 0), "degisim": round(degisim, 2), "durum": durum, "renk": renk}
    except Exception:
        return {"fiyat": 0, "degisim": 0, "durum": "Veri Alınamadı", "renk": "#94a3b8"}


def tum_bist_sembolleri():
    try:
        url = "https://www.isyatirim.com.tr/tr-tr/analiz/hisse/Sayfalar/default.aspx"
        r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
        soup = BeautifulSoup(r.text, "html.parser")
        kodlar = set()
        for a in soup.find_all("a", href=True):
            if "/sirket-karti.aspx?hisse=" in a["href"]:
                kod = a["href"].split("hisse=")[1].split("&")[0].strip().upper()
                if kod and len(kod) <= 6 and kod.isalnum():
                    kodlar.add(kod + ".IS")
        if len(kodlar) > 200:
            print(f"   -> Toplam {len(kodlar)} adet BIST hissesi bulundu.")
            return sorted(list(kodlar))
    except Exception:
        pass

    print("   -> Otomatik liste alinamadi, yedek BIST listesi kullaniliyor...")
    return [
        "AEFES.IS", "AGHOL.IS", "AKBNK.IS", "AKCNS.IS", "AKFGY.IS", "AKSA.IS", "AKSEN.IS", "AKSGY.IS",
        "ALARK.IS", "ALBRK.IS", "ALFAS.IS", "ANELE.IS", "ARCLK.IS", "ARTMS.IS", "ASELS.IS", "ASTOR.IS",
        "AYGAZ.IS", "BERA.IS", "BIGEN.IS", "BIMAS.IS", "BRSAN.IS", "BRYAT.IS", "BTCIM.IS", "CANTE.IS",
        "CCOLA.IS", "CIMSA.IS", "CWENE.IS", "DOAS.IS", "DOHOL.IS", "ECILC.IS", "EGEEN.IS", "EKGYO.IS",
        "ENJSA.IS", "ENKAI.IS", "EREGL.IS", "EUPWR.IS", "EUREN.IS", "FORTE.IS", "FROTO.IS", "GARAN.IS",
        "GENIL.IS", "GESAN.IS", "GRSEL.IS", "GUBRF.IS", "HALKB.IS", "HDFGS.IS", "HEKTS.IS", "ISCTR.IS",
        "ISGYO.IS", "ISMEN.IS", "ISVEA.IS", "KARTN.IS", "KAPLM.IS", "KCHOL.IS", "KCAER.IS", "KONTR.IS",
        "KORDS.IS", "KOZAA.IS", "KOZAL.IS", "KRDMD.IS", "KRPLS.IS", "KTLEV.IS", "KUVVA.IS", "LIDER.IS",
        "MANAS.IS", "MARBL.IS", "MAVI.IS", "MGROS.IS", "MIATK.IS", "ODAS.IS", "ODINE.IS", "OTKAR.IS",
        "OYAKC.IS", "PEKGY.IS", "PETKM.IS", "PGSUS.IS", "QUAGR.IS", "REEDR.IS", "RUZYE.IS", "SAHOL.IS",
        "SASA.IS", "SDTTR.IS", "SISE.IS", "SKBNK.IS", "SMRTG.IS", "SOKM.IS", "TABGD.IS", "TAVHL.IS",
        "TCELL.IS", "TDGYO.IS", "THYAO.IS", "TKFEN.IS", "TOASO.IS", "TRCAS.IS", "TSKB.IS", "TTKOM.IS",
        "TTRAK.IS", "TUKAS.IS", "TUPRS.IS", "TURSG.IS", "ULKER.IS", "VAKBN.IS", "VESTL.IS", "YEOTK.IS",
        "YKBNK.IS", "ZERGY.IS", "ZOREN.IS"
    ]


def rsi_ve_macd_hesapla(close_serisi):
    delta = close_serisi.diff()
    kazanc = delta.clip(lower=0).ewm(alpha=1 / 14, min_periods=14, adjust=False).mean()
    kayip = (-delta.clip(upper=0)).ewm(alpha=1 / 14, min_periods=14, adjust=False).mean()
    rs = kazanc / kayip.replace(0, 1e-9)
    rsi = 100 - (100 / (1 + rs))
    son_rsi = float(rsi.iloc[-1])

    ema12 = close_serisi.ewm(span=12, adjust=False).mean()
    ema26 = close_serisi.ewm(span=26, adjust=False).mean()
    macd = ema12 - ema26
    sinyal = macd.ewm(span=9, adjust=False).mean()

    macd_son, sinyal_son = float(macd.iloc[-1]), float(sinyal.iloc[-1])
    macd_onc, sinyal_onc = float(macd.iloc[-2]), float(sinyal.iloc[-2])

    if macd_onc <= sinyal_onc and macd_son > sinyal_son:
        return round(son_rsi, 1), "AL Kesişimi", "ok"
    if macd_son > sinyal_son:
        return round(son_rsi, 1), "Pozitif", "tobo"
    return round(son_rsi, 1), "Zayıf", "no"


def tepe_fraktal_uyari(df):
    if len(df) < 6:
        return False
    m_sol, m_orta, m_sag1, m_sag2 = df.iloc[-4], df.iloc[-3], df.iloc[-2], df.iloc[-1]
    tepe_f = (
        float(m_orta["High"]) > float(m_sol["High"])
        and float(m_orta["High"]) > float(m_sag1["High"])
        and float(m_orta["High"]) >= float(df["High"].tail(15).max()) * 0.995
    )
    govde_alt = min(float(m_orta["Open"]), float(m_orta["Close"]))
    return tepe_f and float(m_sag1["Close"]) < govde_alt and float(m_sag2["Close"]) < govde_alt


def hedef_ve_stop_hesapla(df, fiyat):
    son20_dip = float(df["Low"].tail(20).min())
    stop_fiyat = round(son20_dip * 0.99, 2)
    if stop_fiyat >= fiyat * 0.99:
        stop_fiyat = round(fiyat * 0.95, 2)

    pencere = df.tail(140)
    maj_tepe = float(pencere["High"].max())
    tepe_idx = pencere["High"].idxmax()
    tepe_sonrasi = pencere.loc[tepe_idx:]
    maj_dip = float(tepe_sonrasi["Low"].min()) if len(tepe_sonrasi) > 2 else son20_dip

    hedef_not = "Fibo 0.618"
    if maj_tepe > maj_dip * 1.10:
        f618 = maj_dip + (maj_tepe - maj_dip) * 0.618
        f786 = maj_dip + (maj_tepe - maj_dip) * 0.786
        f1618 = maj_dip + (maj_tepe - maj_dip) * 1.618
        if fiyat < f618 * 0.97:
            tp1, hedef_not = f618, "Fibo 0.618"
        elif fiyat < f786 * 0.97:
            tp1, hedef_not = f786, "Fibo 0.786"
        else:
            tp1, hedef_not = f1618, "Fibo 1.618"
    else:
        s60_t = float(df["High"].tail(60).max())
        s60_d = float(df["Low"].tail(60).min())
        tp1, hedef_not = s60_d + (s60_t - s60_d) * 1.618, "Fibo 1.618"

    if tp1 <= fiyat * 1.03:
        tp1, hedef_not = fiyat * 1.15, "Trend +15%"

    risk = max(fiyat - stop_fiyat, 0.01)
    rr = round(max(tp1 - fiyat, 0.0) / risk, 1)
    return round(stop_fiyat, 2), round(tp1, 2), rr, hedef_not


def dip_donus_kontrol(df, fiyat, degisim, rsi_val, hacim_orani):
    if len(df) < 80:
        return None
    onceki_donem = df.iloc[:-5]
    son5 = df.iloc[-5:]
    son = df.iloc[-1]

    donem_tepe = float(df["High"].max())
    onceki_dip = float(onceki_donem["Low"].min())
    if onceki_dip <= 0 or donem_tepe <= 0:
        return None

    zirve_dusus = ((donem_tepe - fiyat) / donem_tepe) * 100
    if zirve_dusus < 25.0:
        return None

    dip_mesafe = ((fiyat - onceki_dip) / onceki_dip) * 100
    if not (-5.0 <= dip_mesafe <= 7.5):
        return None

    c_open, c_close = float(son["Open"]), float(son["Close"])
    c_high, c_low = float(son["High"]), float(son["Low"])
    toplam_boy = c_high - c_low
    govde = abs(c_close - c_open)
    alt_fitil = min(c_open, c_close) - c_low

    yesil_mum = c_close > c_open
    uzun_alt_fitil = (toplam_boy > 0) and (alt_fitil >= max(govde * 1.5, toplam_boy * 0.45))
    dip_kirilimi = float(son5["Low"].min()) < onceki_dip * 0.995

    etiket, skor = None, 0
    if dip_kirilimi and fiyat >= onceki_dip * 0.995 and (yesil_mum or uzun_alt_fitil):
        etiket, skor = "Dip Kırılımı + Dönüş", 3
    elif uzun_alt_fitil and rsi_val <= 44.0:
        etiket, skor = "Önceki Dip + Uzun Fitil", 2
    elif yesil_mum and hacim_orani >= 1.25 and rsi_val <= 45.0 and degisim >= 0.5:
        etiket, skor = "Önceki Dip + Hacimli Tepki", 2
    elif dip_kirilimi and rsi_val <= 36.0 and degisim >= 0:
        etiket, skor = "Dip Kırılımı (Aşırı Satım)", 1

    if not etiket:
        return None
    return {
        "onceki_dip": round(onceki_dip, 2),
        "dip_mesafe": round(dip_mesafe, 1),
        "zirve_dusus": round(zirve_dusus, 1),
        "dip_etiket": etiket,
        "dip_skor": skor
    }


def libra_unicorn_ob_fvg_kontrol(df, fiyat):
    if len(df) < 45:
        return None
    p = df.tail(45).reset_index(drop=True)
    if float(p.iloc[-1]["Close"]) <= float(p.iloc[-1]["Open"]):
        return None

    dip_idx = int(p.iloc[5:28]["Low"].idxmin())
    dip_low = float(p.loc[dip_idx, "Low"])
    if dip_idx < 5 or dip_idx > 32:
        return None
    if float(p.iloc[:dip_idx]["High"].max()) < dip_low * 1.08:
        return None

    bos_sonrasi = p.iloc[dip_idx + 1 : -2]
    if len(bos_sonrasi) < 4:
        return None
    bos_tepe_idx = int(bos_sonrasi["High"].idxmax())
    if float(p.loc[bos_tepe_idx, "High"]) < dip_low * 1.10:
        return None
    if float(p.iloc[bos_tepe_idx:]["Low"].min()) < dip_low * 0.99:
        return None

    son3_low = float(p.iloc[-3:]["Low"].min())
    ob_var = False
    for i in range(dip_idx, max(dip_idx - 4, 0), -1):
        if float(p.loc[i, "Close"]) < float(p.loc[i, "Open"]):
            ob_h, ob_l = float(p.loc[i, "High"]), float(p.loc[i, "Low"])
            if ob_l * 0.98 <= son3_low <= ob_h * 1.03 and fiyat >= ob_l:
                ob_var = True
            break

    fvg_var = False
    for k in range(dip_idx + 2, bos_tepe_idx + 1):
        if float(p.loc[k, "Low"]) > float(p.loc[k - 2, "High"]) * 1.005:
            f_alt, f_ust = float(p.loc[k - 2, "High"]), float(p.loc[k, "Low"])
            if f_alt * 0.98 <= son3_low <= f_ust * 1.02 and fiyat >= f_alt:
                fvg_var = True
                break

    if ob_var and fvg_var:
        return "Libra / OB+FVG"
    if ob_var:
        return "Libra (OB Giriş)"
    if fvg_var:
        return "Unicorn (FVG)"
    return None


def sharp_turn_kontrol(df, fiyat):
    if len(df) < 35:
        return None
    onceki = df.iloc[-35:-3]
    dip_fitil = float(onceki["Low"].min())
    if float(onceki["High"].max()) < dip_fitil * 1.10:
        return None
    son3 = df.iloc[-3:]
    if float(df.iloc[-1]["Close"]) <= float(df.iloc[-1]["Open"]):
        return None
    sarkti = float(son3["Low"].min()) < dip_fitil * 0.995
    alt_kapatti = (son3["Close"] < dip_fitil).any()
    if sarkti and not alt_kapatti and fiyat > dip_fitil * 1.005:
        return "Sharp Turn"
    if float(df.iloc[-2]["Close"]) < dip_fitil and fiyat > dip_fitil * 1.005:
        return "Bear Trap"
    return None


def harmonik_2025_kontrol(df, fiyat):
    if len(df) < 65:
        return None
    p = df.tail(70).reset_index(drop=True)
    if float(p.iloc[-1]["Close"]) <= float(p.iloc[-1]["Open"]):
        return None

    x_idx = int(p.iloc[:30]["High"].idxmax())
    x_val = float(p.loc[x_idx, "High"])
    a_bolge = p.iloc[x_idx + 3 : min(x_idx + 28, len(p) - 10)]
    if len(a_bolge) < 4:
        return None
    a_idx = int(a_bolge["Low"].idxmin())
    a_val = float(p.loc[a_idx, "Low"])
    xa = x_val - a_val
    if xa <= 0 or (xa / x_val) < 0.12:
        return None

    b_bolge = p.iloc[a_idx + 2 : len(p) - 4]
    if len(b_bolge) < 3:
        return None
    b_idx = int(b_bolge["High"].idxmax())
    b_val = float(p.loc[b_idx, "High"])
    ab = b_val - a_val
    if ab <= 0:
        return None
    b_oran = ab / xa

    c_bolge = p.iloc[b_idx + 2 :]
    if len(c_bolge) < 3:
        return None
    c_idx = int(c_bolge["Low"].idxmin())
    if c_idx < len(p) - 6:
        return None
    c_val = float(p.loc[c_idx, "Low"])
    c_oran = (b_val - c_val) / ab

    if not (c_val * 1.005 <= fiyat <= c_val * 1.09):
        return None
    if 0.20 <= b_oran <= 0.38 and 0.76 <= c_oran <= 0.99:
        return "Harmonik Alt-Bat"
    if 0.38 < b_oran <= 0.56 and 0.76 <= c_oran <= 1.05:
        return "Harmonik Bat-25"
    if 0.20 <= b_oran <= 0.35 and 1.25 <= c_oran <= 1.45:
        return "Harmonik Shark-25"
    if 0.35 < b_oran <= 0.62 and 1.12 <= c_oran <= 1.45:
        return "Harmonik Cypher"
