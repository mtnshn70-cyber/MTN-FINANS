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
            print(f"   -> Toplam {len(kodlar)} adet BIST hissesi bulundu.", flush=True)
            return sorted(list(kodlar))
    except Exception:
        pass

    print("   -> Otomatik liste alinamadi, yedek BIST listesi kullaniliyor...", flush=True)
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
    return None


def rbr_demand_zone_kontrol(df, fiyat, hacim_orani):
    if len(df) < 40 or float(df.iloc[-1]["Close"]) <= float(df.iloc[-1]["Open"]):
        return False
    rally = df.iloc[-35:-15]
    base = df.iloc[-15:-1]
    rally_artis = (float(rally["High"].max()) - float(rally["Low"].min())) / max(float(rally["Low"].min()), 0.01)
    base_tepe, base_dip = float(base["High"].max()), float(base["Low"].min())
    base_bant = (base_tepe - base_dip) / max(base_dip, 0.01)
    return rally_artis >= 0.12 and 0.04 <= base_bant <= 0.16 and fiyat > base_tepe and float(df.iloc[-2]["Close"]) <= base_tepe and hacim_orani >= 1.20


def golden_cross_kontrol(df):
    if len(df) < 205:
        return False
    ema55 = df["Close"].ewm(span=55, adjust=False).mean()
    ema200 = df["Close"].ewm(span=200, adjust=False).mean()
    return float(ema55.iloc[-1]) > float(ema200.iloc[-1]) and float(ema55.iloc[-6]) <= float(ema200.iloc[-6])


def wyckoff_kontrol(df, fiyat, degisim, hacim_orani):
    if len(df) < 75:
        return None
    onceki_bolge = df.iloc[-85:-35] if len(df) >= 85 else df.iloc[:-35]
    b_fazi = df.iloc[-35:-4]
    if len(onceki_bolge) < 10 or len(b_fazi) < 20:
        return None
    eski_tepe = float(onceki_bolge["High"].max())
    ar_tavan, sc_dip = float(b_fazi["High"].max()), float(b_fazi["Low"].min())
    if sc_dip <= 0 or ar_tavan <= sc_dip:
        return None
    bant = ((ar_tavan - sc_dip) / sc_dip) * 100
    if not (eski_tepe >= ar_tavan * 1.12 and 8.0 <= bant <= 32.0):
        return None
    yesil = float(df.iloc[-1]["Close"]) > float(df.iloc[-1]["Open"])
    if float(df.iloc[-4:]["Low"].min()) < sc_dip * 0.99 and (sc_dip * 1.005 <= fiyat <= sc_dip * 1.08) and yesil and degisim > 0:
        return "Wyckoff Sarsıntı (C)"
    if fiyat > ar_tavan and fiyat <= ar_tavan * 1.07 and float(df.iloc[-2]["Close"]) <= ar_tavan * 1.02 and yesil and hacim_orani >= 1.20:
        return "Wyckoff Kırılım (D)"
    return None


def cekic_teyit_kontrol(df):
    if len(df) < 20:
        return False
    c, t = df.iloc[-2], df.iloc[-1]
    c_o, c_c, c_h, c_l = float(c["Open"]), float(c["Close"]), float(c["High"]), float(c["Low"])
    boy = c_h - c_l
    if boy <= 0:
        return False
    govde = abs(c_c - c_o)
    alt_f = min(c_o, c_c) - c_l
    ust_f = c_h - max(c_o, c_c)
    cekic_ok = alt_f >= max(govde * 2.0, boy * 0.55) and ust_f <= boy * 0.15
    s15_d = float(df["Low"].iloc[-16:-1].min())
    s15_t = float(df["High"].iloc[-16:-1].max())
    dipte = (c_l <= s15_d * 1.03) and (s15_t > c_l * 1.07)
    teyit_ok = float(t["Close"]) > float(t["Open"]) and float(t["Close"]) > c_h
    return cekic_ok and dipte and teyit_ok


def ikili_dip_kontrol(df):
    if len(df) < 45:
        return False
    p = df.tail(55).reset_index(drop=True)
    n = len(p)
    fiyat, onc = float(p["Close"].iloc[-1]), float(p["Close"].iloc[-2])
    idx1 = int(p.iloc[: n // 2]["Low"].idxmin())
    idx2 = int(p.iloc[n // 2 : -1]["Low"].idxmin())
    if (idx2 - idx1) < 8:
        return False
    d1, d2 = float(p.loc[idx1, "Low"]), float(p.loc[idx2, "Low"])
    if not (d1 * 0.96 <= d2 <= d1 * 1.04):
        return False
    boyun = float(p.iloc[idx1 : idx2 + 1]["High"].max())
    if boyun < max(d1, d2) * 1.06:
        return False
    return (fiyat >= boyun) and (fiyat <= boyun * 1.06) and (onc <= boyun * 1.02)


def formasyon_bul(df, fiyat, degisim, sma20, sma50, hacim_orani):
    res = libra_unicorn_ob_fvg_kontrol(df, fiyat)
    if res:
        return res, "libra"
    res = harmonik_2025_kontrol(df, fiyat)
    if res:
        return res, "harmonik"
    res = sharp_turn_kontrol(df, fiyat)
    if res:
        return res, "sharp"
    res = wyckoff_kontrol(df, fiyat, degisim, hacim_orani)
    if res:
        return res, "wyckoff"
    if rbr_demand_zone_kontrol(df, fiyat, hacim_orani):
        return "RBR Kırılım", "rbr"
    if degisim >= 0 and golden_cross_kontrol(df):
        return "Golden Cross", "golden"
    if cekic_teyit_kontrol(df):
        return "Çekiç + Teyit", "cekic"
    if degisim >= 0 and ikili_dip_kontrol(df):
        return "İkili Dip (W)", "ikilidip"

    son60 = df.tail(60)
    dip_60, tepe_60 = float(son60["Low"].min()), float(son60["High"].max())
    dip_son20 = float(df["Low"].tail(20).min())
    dip_onc40 = float(df["Low"].iloc[-60:-20].min()) if len(df) >= 60 else dip_60
    dip_uzak = ((fiyat - dip_60) / dip_60) * 100 if dip_60 > 0 else 0
    tepe_mes = ((tepe_60 - fiyat) / tepe_60) * 100 if tepe_60 > 0 else 0
    yuks_dip = (dip_son20 > dip_onc40 * 1.03) and (fiyat > sma20) and (tepe_mes < 25)

    if yuks_dip and degisim >= 0:
        return "TOBO / Zikzak", "tobo"
    if fiyat > sma20 and fiyat > sma50 and hacim_orani >= 1.15 and degisim >= 0:
        return "Güçlü (Hacimli)", "ok"
    if yuks_dip and (-4.0 <= degisim < 0) and (hacim_orani <= 1.1):
        return "Retest / İzle", "retest"
    if dip_uzak >= 8 and hacim_orani >= 1.3 and degisim >= 0:
        return "Dönüş Adayı", "warn"
    return "Ele", "no"


def grafik_ciz(hisse_kodu, df, stop_fiyat, tp1_fiyat, durum_metin):
    try:
        veri = df.tail(85).copy()
        veri["EMA55"] = df["Close"].ewm(span=55, adjust=False).mean().tail(85)
        veri["SMA20"] = df["Close"].rolling(20).mean().tail(85)

        plt.style.use("dark_background")
        fig, (ax1, ax2) = plt.subplots(
            2, 1, figsize=(7.5, 4.7), gridspec_kw={"height_ratios": [3.2, 1]}, sharex=True
        )
        fig.patch.set_facecolor("#0f172a")
        ax1.set_facecolor("#1e293b")
        ax2.set_facecolor("#1e293b")

        ax1.plot(veri.index, veri["Close"], color="#38bdf8", linewidth=1.8, label="Kapanış")
        ax1.plot(veri.index, veri["SMA20"], color="#facc15", linewidth=1.1, linestyle="--", label="SMA20")
        ax1.plot(veri.index, veri["EMA55"], color="#a855f7", linewidth=1.2, linestyle="-.", label="EMA55")
        ax1.axhline(stop_fiyat, color="#ef4444", linestyle=":", linewidth=1.2, label=f"Stop: {stop_fiyat:.2f}")
        ax1.axhline(tp1_fiyat, color="#22c55e", linestyle=":", linewidth=1.2, label=f"TP1: {tp1_fiyat:.2f}")

        ax1.set_title(f"{hisse_kodu} | {durum_metin} (Stop: {stop_fiyat:.2f} / TP1: {tp1_fiyat:.2f})", color="#f8fafc", fontsize=10.5, pad=8)
        ax1.grid(color="#334155", linestyle=":", linewidth=0.7)
        ax1.legend(loc="upper left", fontsize=7.5, frameon=False, ncol=2)
        ax1.tick_params(colors="#94a3b8", labelsize=8)

        renkler = ["#22c55e" if c >= o else "#ef4444" for c, o in zip(veri["Close"], veri["Open"])]
        ax2.bar(veri.index, veri["Volume"], color=renkler, alpha=0.8, width=0.7)
        ax2.set_ylabel("Hacim", color="#94a3b8", fontsize=8)
        ax2.grid(color="#334155", linestyle=":", linewidth=0.7)
        ax2.tick_params(colors="#94a3b8", labelsize=7)

        plt.tight_layout()
        dosya = os.path.join(GRAFIK_KLASORU, f"{hisse_kodu}.png")
        plt.savefig(dosya, dpi=105, facecolor=fig.get_facecolor())
        plt.close(fig)
        return f"mtn_grafikler/{hisse_kodu}.png"
    except Exception:
        plt.close("all")
        return ""


def teknik_tarama():
    semboller = tum_bist_sembolleri()
    sonuclar = []
    dip_donusler = []
    paket_boyutu = 50
    toplam = len(semboller)

    print(f"   Toplam {toplam} hisse 50'serli paketlerle taraniyor...", flush=True)

    for baslangic in range(0, toplam, paket_boyutu):
        paket = semboller[baslangic:baslangic + paket_boyutu]
        print(f"   Paket: {baslangic + 1} - {min(baslangic + paket_boyutu, toplam)} / {toplam}", flush=True)
        try:
            veriler = yf.download(
                paket, period="1y", interval="1d", group_by="ticker",
                progress=False, threads=True
            )
            if veriler is None or veriler.empty:
                continue

            multi = isinstance(veriler.columns, pd.MultiIndex)
            mevcut_semboller = set(veriler.columns.get_level_values(0)) if multi else set()

            for sembol in paket:
                kod = sembol.replace(".IS", "")
                try:
                    if multi:
                        if sembol not in mevcut_semboller:
                            continue
                        df = temiz_df(veriler[sembol])
                    else:
                        if len(paket) != 1:
                            continue
                        df = temiz_df(veriler)

                    if len(df) < 40:
                        continue

                    son, onceki = df.iloc[-1], df.iloc[-2]
                    fiyat = float(son["Close"])
                    if fiyat <= 0:
                        continue

                    degisim = ((fiyat - float(onceki["Close"])) / float(onceki["Close"])) * 100
                    hacim = float(son["Volume"])
                    islem_hacmi_tl = fiyat * hacim
                    ort_hacim_20 = float(df["Volume"].tail(20).mean())
                    hacim_orani = hacim / ort_hacim_20 if ort_hacim_20 > 0 else 0

                    rsi_val, macd_durum, macd_sinif = rsi_ve_macd_hesapla(df["Close"])
                    stop_fiyat, tp1_fiyat, rr, hedef_not = hedef_ve_stop_hesapla(df, fiyat)

                    dip_bilgi = dip_donus_kontrol(df, fiyat, degisim, rsi_val, hacim_orani)
                    if dip_bilgi:
                        dip_donusler.append({
                            "hisse": kod, "fiyat": round(fiyat, 2), "degisim": round(degisim, 2),
                            "hacim_orani": round(hacim_orani, 2), "rsi": rsi_val,
                            "stop": stop_fiyat, "tp1": tp1_fiyat, "rr": rr,
                            "onceki_dip": dip_bilgi["onceki_dip"], "dip_mesafe": dip_bilgi["dip_mesafe"],
                            "zirve_dusus": dip_bilgi["zirve_dusus"], "dip_etiket": dip_bilgi["dip_etiket"],
                            "dip_skor": dip_bilgi["dip_skor"], "df": df
                        })

                    atr_yuzde = float(((df["High"] - df["Low"]) / df["Low"].replace(0, 1e-9)).tail(14).mean() * 100)
                    sma20 = float(df["Close"].tail(20).mean())
                    sma50 = float(df["Close"].tail(50).mean()) if len(df) >= 50 else sma20
                    dip_45 = float(df["Low"].tail(45).min())
                    dip_uzaklik = ((fiyat - dip_45) / dip_45) * 100 if dip_45 > 0 else 0

                    durum, durum_sinif = formasyon_bul(df, fiyat, degisim, sma20, sma50, hacim_orani)
                    if durum_sinif == "no":
                        continue

                    tepe_uyari = tepe_fraktal_uyari(df)

                    yildiz_aday = (
                        durum_sinif in ("libra", "harmonik", "sharp", "wyckoff", "rbr", "golden", "cekic", "ikilidip", "ok", "tobo")
                        and not tepe_uyari and rr >= 2.0 and macd_sinif in ("ok", "tobo")
                        and (42.0 <= rsi_val <= 68.0) and (hacim_orani >= 1.15) and (dip_uzaklik <= 45.0)
                    )

                    gunluk_alsat = (
                        islem_hacmi_tl >= 50_000_000 and hacim_orani >= 1.50 and atr_yuzde >= 2.5
                        and (0.5 <= degisim <= 8.5) and macd_sinif in ("ok", "tobo")
                        and (48.0 <= rsi_val <= 68.0) and not tepe_uyari and rr >= 1.5
                    )

                    sonuclar.append({
                        "hisse": kod, "fiyat": round(fiyat, 2), "degisim": round(degisim, 2),
                        "hacim_orani": round(hacim_orani, 2), "hacim_tl_m": round(islem_hacmi_tl / 1_000_000, 1),
                        "atr_yuzde": round(atr_yuzde, 1), "rsi": rsi_val,
                        "macd_durum": macd_durum, "macd_sinif": macd_sinif,
                        "stop": stop_fiyat, "tp1": tp1_fiyat, "rr": rr, "hedef_not": hedef_not,
                        "tepe_uyari": tepe_uyari, "durum": durum, "durum_sinif": durum_sinif,
                        "yildiz": yildiz_aday, "alsat": gunluk_alsat, "df": df
                    })
                except Exception:
                    continue
        except Exception:
            continue

    sira = {
        "libra": 11, "harmonik": 10, "sharp": 9, "wyckoff": 8, "rbr": 7,
        "golden": 6, "cekic": 5, "ikilidip": 4, "tobo": 3, "ok": 2, "retest": 1, "warn": 0
    }
    sonuclar.sort(
        key=lambda x: (1 if x["alsat"] else 0, 1 if x["yildiz"] else 0, sira.get(x["durum_sinif"], 0), x["rr"], x["hacim_orani"]),
        reverse=True
    )
    en_iyiler = sonuclar[:75]

    dip_donusler.sort(key=lambda x: (x["dip_skor"], x["hacim_orani"], x["zirve_dusus"]), reverse=True)
    en_iyi_dipler = dip_donusler[:30]

    print(f"   Ana liste: {len(en_iyiler)} | Ayri Dip Donus: {len(en_iyi_dipler)}. Grafikler ciziliyor...", flush=True)

    cizilenler = {}
    for item in en_iyiler:
        yol = grafik_ciz(item["hisse"], item["df"], item["stop"], item["tp1"], item["durum"])
        item["grafik"] = yol
        cizilenler[item["hisse"]] = yol
        del item["df"]

    for item in en_iyi_dipler:
        if item["hisse"] in cizilenler:
            item["grafik"] = cizilenler[item["hisse"]]
        else:
            item["grafik"] = grafik_ciz(item["hisse"], item["df"], item["stop"], item["tp1"], item["dip_etiket"])
        del item["df"]

    return en_iyiler, en_iyi_dipler, toplam


def kap_tarama():
    sorgu = urllib.parse.quote('KAP ihale OR sözleşme OR "geri alım" OR temettü OR VBTS OR "yeni iş"')
    rss_url = f"https://news.google.com/rss/search?q={sorgu}+when:1d&hl=tr&gl=TR&ceid=TR:tr"
    bulunanlar = []
    try:
        r = requests.get(rss_url, headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
        r.raise_for_status()
        soup = BeautifulSoup(r.content, "xml")
        for item in soup.find_all("item"):
            baslik = item.title.text if item.title else ""
            tarih = item.pubDate.text if item.pubDate else ""
            link = item.link.text if item.link else ""
            if any(k in baslik.lower() for k in ANAHTAR_KELIMELER):
                bulunanlar.append({"baslik": baslik, "tarih": tarih, "link": link})
    except Exception:
        pass
    return bulunanlar[:25]


def telegram_bildirim_gonder(teknik_liste, dip_liste, xu100):
    token = os.environ.get("TELEGRAM_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        print("   -> Telegram bilgisi tanimli degil, bildirim atlandi.", flush=True)
        return

    zaman = datetime.datetime.now().strftime("%d.%m.%Y %H:%M")
    alsatlar = [s for s in teknik_liste if s["alsat"]]
    yildizlar = [s for s in teknik_liste if s["yildiz"] and not s["alsat"]][:6]
    dipler = dip_liste[:5]

    satirlar = [
        f"📊 <b>MTN FİNANS TARAMA ÖZETİ</b> ({zaman})",
        f"📈 <b>XU100:</b> {xu100['fiyat']:.0f} ({xu100['degisim']:+.2f}%) — {xu100['durum']}",
        ""
    ]

    if alsatlar:
        satirlar.append(f"❗ <b>GÜNLÜK AL-SAT ADAYLARI ({len(alsatlar)}):</b>")
        for s in alsatlar[:8]:
            satirlar.append(
                f"• <b>{s['hisse']}</b> {s['fiyat']:.2f} TL ({s['degisim']:+.1f}%) | "
                f"Stop: {s['stop']:.2f} | TP1: {s['tp1']:.2f} (1:{s['rr']:.1f}) | {s['durum']}"
            )
        satirlar.append("")
    else:
        satirlar.append("❗ <b>Günlük Al-Sat:</b> Bugün kritere uyan hisse yok.\n")

    if yildizlar:
        satirlar.append(f"⭐ <b>YILDIZ ADAYLAR (İlk {len(yildizlar)}):</b>")
        for s in yildizlar:
            satirlar.append(
                f"• <b>{s['hisse']}</b> {s['fiyat']:.2f} TL ({s['degisim']:+.1f}%) | "
                f"Stop: {s['stop']:.2f} | TP1: {s['tp1']:.2f} (1:{s['rr']:.1f}) | {s['durum']}"
            )
        satirlar.append("")

    if dipler:
        satirlar.append(f"🧲 <b>DİP DÖNÜŞ ADAYLARI (İlk {len(dipler)}):</b>")
        for d in dipler:
            satirlar.append(
                f"• <b>{d['hisse']}</b> {d['fiyat']:.2f} TL ({d['degisim']:+.1f}%) | "
                f"Dip: {d['onceki_dip']:.2f} | {d['dip_etiket']}"
            )
        satirlar.append("")

    satirlar.append(f"🔗 <a href='{PANEL_LINK}'>Canlı Paneli Aç</a>")
    mesaj = "\n".join(satirlar)

    try:
        url = f"https://api.telegram.org/bot{token}/sendMessage"
        r = requests.post(
            url,
            data={"chat_id": chat_id, "text": mesaj, "parse_mode": "HTML", "disable_web_page_preview": True},
            timeout=15
        )
        if r.status_code == 200:
            print("   -> Telegram bildirimi basariyla gonderildi!", flush=True)
        else:
            print(f"   -> Telegram hatasi: {r.status_code} - {r.text}", flush=True)
    except Exception as e:
        print(f"   -> Telegram gonderim hatasi: {e}", flush=True)


def html_olustur(teknik_liste, dip_liste, kap_liste, taranan_sayi, xu100):
    zaman = datetime.datetime.now().strftime("%d.%m.%Y %H:%M")
    varsayilan = teknik_liste[0] if teknik_liste else (dip_liste[0] if dip_liste else {"hisse": "THYAO", "grafik": ""})

    sayim = lambda kat: sum(1 for s in teknik_liste if s["durum_sinif"] == kat)
    yildiz_sayisi = sum(1 for s in teknik_liste if s["yildiz"])
    alsat_liste = [s for s in teknik_liste if s["alsat"]]
    alsat_sayisi = len(alsat_liste)
    dip_sayisi = len(dip_liste)

    alsat_satirlar = ""
    for s in alsat_liste:
        alsat_satirlar += f"""
        <tr class="alsat-row" onclick="grafikGoster('{s['hisse']}', '{s['grafik']}', false)" style="cursor:pointer;">
            <td><span>❗</span> <strong class="ticker">{s['hisse']}</strong></td>
            <td><strong>{s['fiyat']:.2f}</strong></td>
            <td style="color:#4ade80; font-weight:700;">{s['degisim']:+.2f}%</td>
            <td><strong>{s['hacim_orani']:.2f}x</strong> <span style="color:#94a3b8; font-size:11px;">({s['hacim_tl_m']:.0f}M TL)</span></td>
            <td style="color:#facc15; font-weight:600;">%{s['atr_yuzde']:.1f}</td>
            <td style="color:#4ade80; font-weight:600;">{s['rsi']:.1f}</td>
            <td><span class="badge {s['macd_sinif']}">{s['macd_durum']}</span></td>
            <td style="color:#f87171;">{s['stop']:.2f}</td>
            <td style="color:#4ade80;">{s['tp1']:.2f}</td>
            <td style="color:#4ade80; font-weight:700;">1:{s['rr']:.1f}</td>
            <td><span class="badge {s['durum_sinif']}">{s['durum']}</span></td>
        </tr>"""
    if not alsat_satirlar:
        alsat_satirlar = '<tr><td colspan="11" style="color:#94a3b8; text-align:center; padding:12px;">Bugün günlük al-sat kriterlerine tam uyan hisse yok.</td></tr>'

    dip_satirlar = ""
    for d in dip_liste:
        d_renk = "#4ade80" if d["degisim"] > 0 else ("#f87171" if d["degisim"] < 0 else "#94a3b8")
        dip_satirlar += f"""
        <tr class="dip-row" onclick="grafikGoster('{d['hisse']}', '{d['grafik']}', true)" style="cursor:pointer;">
            <td><strong class="ticker">{d['hisse']}</strong></td>
            <td><strong>{d['fiyat']:.2f}</strong></td>
            <td style="color:{d_renk}; font-weight:600;">{d['degisim']:+.2f}%</td>
            <td>{d['onceki_dip']:.2f} <span style="color:#2dd4bf; font-size:11px;">({d['dip_mesafe']:+.1f}%)</span></td>
            <td style="color:#f87171;">-%{d['zirve_dusus']:.1f}</td>
            <td>{d['hacim_orani']:.2f}x</td>
            <td style="color:#facc15; font-weight:600;">{d['rsi']:.1f}</td>
            <td style="color:#f87171;">{d['stop']:.2f}</td>
            <td style="color:#4ade80;">{d['tp1']:.2f}</td>
            <td style="color:#4ade80; font-weight:700;">1:{d['rr']:.1f}</td>
            <td><span class="badge dipbadge">{d['dip_etiket']}</span></td>
        </tr>"""
    if not dip_satirlar:
        dip_satirlar = '<tr><td colspan="11" style="color:#94a3b8; text-align:center; padding:12px;">Bugün önceki dip / dip kırılımında dönüş teyidi veren hisse yok.</td></tr>'

    ana_satirlar = ""
    for s in teknik_liste:
        renk = "#4ade80" if s["degisim"] > 0 else ("#f87171" if s["degisim"] < 0 else "#94a3b8")
        rsi_renk = "#f87171" if s["rsi"] >= 70 else ("#4ade80" if 42 <= s["rsi"] <= 68 else "#94a3b8")
        rr_renk = "#4ade80" if s["rr"] >= 2.0 else ("#facc15" if s["rr"] >= 1.5 else "#f87171")
        y_flag = "evet" if s["yildiz"] else "hayir"
        a_flag = "evet" if s["alsat"] else "hayir"
        row_cls = "hisse-satir alsat-row" if s["alsat"] else ("hisse-satir yildiz-row" if s["yildiz"] else "hisse-satir")
        etiket = ("❗ " if s["alsat"] else "") + ("⭐ " if s["yildiz"] else "")
        uyari = ' <span style="color:#f87171;" title="Tepe Fraktal Uyarısı">⚠️</span>' if s["tepe_uyari"] else ""

        ana_satirlar += f"""
        <tr class="{row_cls}" data-hisse="{s['hisse']}" data-durum="{s['durum_sinif']}" data-yildiz="{y_flag}" data-alsat="{a_flag}" onclick="grafikGoster('{s['hisse']}', '{s['grafik']}', false)" style="cursor:pointer;">
            <td>{etiket}<strong class="ticker">{s['hisse']}</strong>{uyari}</td>
            <td><strong>{s['fiyat']:.2f}</strong></td>
            <td style="color:{renk}; font-weight:600;">{s['degisim']:+.2f}%</td>
            <td>{s['hacim_orani']:.2f}x</td>
            <td style="color:{rsi_renk}; font-weight:600;">{s['rsi']:.1f}</td>
            <td><span class="badge {s['macd_sinif']}">{s['macd_durum']}</span></td>
            <td style="color:#f87171;">{s['stop']:.2f}</td>
            <td style="color:#4ade80;" title="{s['hedef_not']}">{s['tp1']:.2f}</td>
            <td style="color:{rr_renk}; font-weight:700;">1:{s['rr']:.1f}</td>
            <td><span class="badge {s['durum_sinif']}">{s['durum']}</span></td>
        </tr>"""

    kap_html = "".join(
        f'<div class="kap-item"><a href="{k["link"]}" target="_blank">{k["baslik"]}</a><div class="kap-date">{k["tarih"]}</div></div>'
        for k in kap_liste
    ) or "<p>Son 24 saatte filtreye takılan haber bulunamadı.</p>"

    xu_metin = f"XU100: {xu100['fiyat']:.0f} ({xu100['degisim']:+.2f}%) — {xu100['durum']}" if xu100["fiyat"] > 0 else "XU100: Veri Alınamadı"

    html = f"""<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="UTF-8">
<title>MTN FİNANS — Pro BIST Paneli</title>
<style>
    * {{ box-sizing: border-box; }}
    body {{ font-family: 'Segoe UI', Arial, sans-serif; background: #0f172a; color: #e2e8f0; margin: 0; padding: 16px; }}
    .container {{ max-width: 1680px; margin: 0 auto; }}
    .header {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; border-bottom: 1px solid #334155; padding-bottom: 12px; flex-wrap: wrap; gap: 10px; }}
    .header h1 {{ margin: 0; font-size: 21px; color: #f8fafc; }}
    .barometre {{ background: #1e293b; border: 1px solid {xu100['renk']}; color: {xu100['renk']}; padding: 6px 12px; border-radius: 8px; font-size: 13px; font-weight: 600; }}
    .alsat-card {{ background: linear-gradient(135deg, rgba(239,68,68,0.14), rgba(30,41,59,0.96)); border: 1px solid #ef4444; border-radius: 12px; padding: 14px; margin-bottom: 16px; }}
    .alsat-card h2 {{ margin: 0 0 10px 0; font-size: 15px; color: #fca5a5; border-bottom: 1px solid rgba(239,68,68,0.35); padding-bottom: 8px; display: flex; justify-content: space-between; }}
    .dip-card {{ background: linear-gradient(135deg, rgba(20,184,166,0.14), rgba(30,41,59,0.96)); border: 1px solid #14b8a6; border-radius: 12px; padding: 14px; margin-bottom: 16px; }}
    .dip-card h2 {{ margin: 0 0 10px 0; font-size: 15px; color: #5eead4; border-bottom: 1px solid rgba(20,184,166,0.35); padding-bottom: 8px; display: flex; justify-content: space-between; }}
    .filter-bar {{ display: flex; gap: 6px; margin-bottom: 12px; flex-wrap: wrap; align-items: center; }}
    .search-input {{ background: #0f172a; border: 1px solid #475569; color: #f8fafc; padding: 6px 10px; border-radius: 6px; font-size: 13px; width: 115px; text-transform: uppercase; }}
    .f-btn {{ background: #334155; color: #e2e8f0; border: none; padding: 5px 9px; border-radius: 6px; font-size: 11.5px; font-weight: 600; cursor: pointer; }}
    .f-btn:hover, .f-btn.active {{ background: #0ea5e9; color: #fff; }}
    .f-btn.alsat-btn {{ background: rgba(239,68,68,0.25); color: #fca5a5; border: 1px solid #ef4444; }}
    .f-btn.star-btn {{ background: rgba(234,179,8,0.2); color: #facc15; border: 1px solid #ca8a04; }}
    .f-btn.smc-btn {{ background: rgba(139,92,246,0.2); color: #c4b5fd; border: 1px solid #7c3aed; }}
    .f-btn.wyckoff-btn {{ background: rgba(236,72,153,0.2); color: #f472b6; border: 1px solid #db2777; }}
    .grid {{ display: grid; grid-template-columns: 1.35fr 0.95fr; gap: 16px; align-items: start; }}
    .card {{ background: #1e293b; border-radius: 12px; padding: 15px; margin-bottom: 16px; }}
    .card h2 {{ margin: 0 0 10px 0; font-size: 15px; color: #38bdf8; border-bottom: 1px solid #334155; padding-bottom: 8px; display: flex; justify-content: space-between; align-items: center; }}
    .table-wrap {{ max-height: 540px; overflow-y: auto; overflow-x: auto; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 12.5px; }}
    th, td {{ padding: 8px 6px; text-align: left; border-bottom: 1px solid #334155; white-space: nowrap; }}
    th {{ color: #94a3b8; font-weight: 600; position: sticky; top: 0; background: #1e293b; z-index: 1; }}
    .alsat-card th {{ background: #261b26; color: #fca5a5; }}
    .dip-card th {{ background: #132a2e; color: #5eead4; }}
    tr:hover {{ background: #263349; }}
    tr.alsat-row {{ background: rgba(239,68,68,0.10); }}
    tr.dip-row {{ background: rgba(20,184,166,0.08); }}
    tr.yildiz-row {{ background: rgba(234,179,8,0.08); }}
    .ticker {{ color: #38bdf8; font-weight: 700; }}
    .badge {{ padding: 3px 6px; border-radius: 6px; font-size: 11px; font-weight: 600; white-space: nowrap; }}
    .badge.dipbadge {{ background: rgba(20,184,166,0.25); color: #5eead4; border: 1px solid #14b8a6; }}
    .badge.libra {{ background: rgba(139,92,246,0.25); color: #c4b5fd; border: 1px solid #8b5cf6; }}
    .badge.harmonik {{ background: rgba(6,182,212,0.22); color: #67e8f9; border: 1px solid #0891b2; }}
    .badge.sharp {{ background: rgba(244,63,94,0.22); color: #fda4af; border: 1px solid #e11d48; }}
    .badge.wyckoff {{ background: rgba(236,72,153,0.2); color: #f472b6; border: 1px solid #db2777; }}
    .badge.rbr {{ background: rgba(16,185,129,0.22); color: #6ee7b7; border: 1px solid #059669; }}
    .badge.golden {{ background: rgba(234,179,8,0.25); color: #fde047; border: 1px solid #ca8a04; }}
    .badge.cekic {{ background: rgba(249,115,22,0.2); color: #fb923c; border: 1px solid #ea580c; }}
    .badge.ikilidip {{ background: rgba(20,184,166,0.2); color: #2dd4bf; border: 1px solid #0d9488; }}
    .badge.tobo {{ background: rgba(56,189,248,0.2); color: #38bdf8; border: 1px solid #0284c7; }}
    .badge.ok {{ background: rgba(22,163,74,0.2); color: #4ade80; }}
    .badge.retest {{ background: rgba(168,85,247,0.2); color: #c084fc; border: 1px solid #9333ea; }}
    .badge.warn {{ background: rgba(234,179,8,0.2); color: #facc15; }}
    .badge.no {{ background: rgba(220,38,38,0.2); color: #f87171; }}
    .chart-box {{ text-align: center; background: #0f172a; border-radius: 8px; padding: 8px; }}
    .chart-box img {{ width: 100%; height: auto; border-radius: 6px; }}
    .tv-btn {{ background: #0ea5e9; color: #fff; text-decoration: none; font-size: 12px; padding: 5px 10px; border-radius: 6px; font-weight: 600; }}
    .kap-item {{ padding: 9px 0; border-bottom: 1px solid #334155; }}
    .kap-item a {{ color: #e2e8f0; text-decoration: none; font-weight: 500; font-size: 13.5px; }}
    .kap-date {{ color: #94a3b8; font-size: 11px; margin-top: 3px; }}
    @media (max-width: 1150px) {{ .grid {{ grid-template-columns: 1fr; }} }}
</style>
</head>
<body>
<div class="container">
    <div class="header">
        <div>
            <h1>📊 MTN FİNANS — Pro BIST SMC, Harmonik & Günlük Al-Sat Paneli</h1>
            <span style="color:#94a3b8; font-size:12px;">Son Güncelleme: {zaman} | {taranan_sayi} hisse | {alsat_sayisi} ❗ Günlük Al-Sat | {yildiz_sayisi} ⭐ Yıldız | {dip_sayisi} 🧲 Dip Dönüş</span>
        </div>
        <div class="barometre">{xu_metin}</div>
    </div>

    <div class="alsat-card">
        <h2><span>❗ GÜNLÜK AL-SAT (DAY TRADE) ADAYLARI ({alsat_sayisi} hisse)</span></h2>
        <div class="table-wrap" style="max-height: 240px;">
            <table>
                <thead><tr><th>Hisse</th><th>Fiyat</th><th>Günlük</th><th>Hacim (TL)</th><th>ATR %</th><th>RSI</th><th>MACD</th><th>Stop</th><th>TP1</th><th>R:R</th><th>Sinyal</th></tr></thead>
                <tbody>{alsat_satirlar}</tbody>
            </table>
        </div>
    </div>

    <div class="grid">
        <div class="card">
            <h2><span>🔥 Tüm BIST Sinyalleri (Stop & Fibo 0.618 R:R Hesaplı)</span></h2>
            <div class="filter-bar">
                <input type="text" id="aramaKutusu" class="search-input" placeholder="Hisse ara..." onkeyup="filtrele()">
                <button class="f-btn alsat-btn" onclick="kategoriSec('alsat', this)">❗ Al-Sat ({alsat_sayisi})</button>
                <button class="f-btn star-btn" onclick="kategoriSec('yildiz', this)">⭐ Yıldız ({yildiz_sayisi})</button>
                <button class="f-btn smc-btn" onclick="kategoriSec('libra', this)">Libra/OB ({sayim('libra')})</button>
                <button class="f-btn smc-btn" onclick="kategoriSec('harmonik', this)">Harmonik ({sayim('harmonik')})</button>
                <button class="f-btn smc-btn" onclick="kategoriSec('sharp', this)">Sharp/Trap ({sayim('sharp')})</button>
                <button class="f-btn wyckoff-btn" onclick="kategoriSec('wyckoff', this)">Wyckoff ({sayim('wyckoff')})</button>
                <button class="f-btn" onclick="kategoriSec('rbr', this)">RBR ({sayim('rbr')})</button>
                <button class="f-btn" onclick="kategoriSec('golden', this)">Golden ({sayim('golden')})</button>
                <button class="f-btn active" onclick="kategoriSec('hepsi', this)">Tümü</button>
                <button class="f-btn" onclick="kategoriSec('cekic', this)">Çekiç</button>
                <button class="f-btn" onclick="kategoriSec('ikilidip', this)">İkili Dip</button>
                <button class="f-btn" onclick="kategoriSec('tobo', this)">TOBO</button>
                <button class="f-btn" onclick="kategoriSec('ok', this)">Güçlü</button>
                <button class="f-btn" onclick="kategoriSec('retest', this)">Retest</button>
            </div>
            <div class="table-wrap">
                <table>
                    <thead><tr><th>Hisse</th><th>Fiyat</th><th>Günlük</th><th>Hacim</th><th>RSI</th><th>MACD</th><th>Stop</th><th>TP1</th><th>R:R</th><th>Model / Sinyal</th></tr></thead>
                    <tbody>{ana_satirlar}</tbody>
                </table>
            </div>
        </div>

        <div class="card" id="grafik-karti">
            <h2>
                <span id="aktif-baslik">📉 Grafik: {varsayilan['hisse']}</span>
                <a id="tv-dis-link" href="https://tr.tradingview.com/chart/?symbol=BIST:{varsayilan['hisse']}" target="_blank" class="tv-btn">TradingView'da Aç ↗</a>
            </h2>
            <div class="chart-box"><img id="aktif-grafik" src="{varsayilan['grafik']}" alt="Grafik"></div>
        </div>
    </div>

    <div class="dip-card">
        <h2><span>🧲 ÖNCEKİ DİP & DİP KIRILIMI — DÖNÜŞ ADAYLARI (Bağımsız Liste — {dip_sayisi} hisse)</span></h2>
        <div class="table-wrap" style="max-height: 320px;">
            <table>
                <thead><tr><th>Hisse</th><th>Fiyat</th><th>Günlük</th><th>Önceki Dip (Fark)</th><th>Zirveden</th><th>Hacim</th><th>RSI</th><th>Stop</th><th>TP1</th><th>R:R</th><th>Dip Dönüş Sinyali</th></tr></thead>
                <tbody>{dip_satirlar}</tbody>
            </table>
        </div>
    </div>

    <div class="card">
        <h2>📰 Son 24 Saat — A Sınıfı KAP Haberleri ({len(kap_liste)} adet)</h2>
        {kap_html}
    </div>
</div>

<script>
let seciliKategori = 'hepsi';
function grafikGoster(sembol, imgYolu, yukariKaydir) {{
    document.getElementById('aktif-baslik').innerText = '📉 Grafik: ' + sembol;
    document.getElementById('tv-dis-link').href = 'https://tr.tradingview.com/chart/?symbol=BIST:' + sembol;
    document.getElementById('aktif-grafik').src = imgYolu;
    if (yukariKaydir) {{
        document.getElementById('grafik-karti').scrollIntoView({{ behavior: 'smooth', block: 'center' }});
    }}
}}
function kategoriSec(kat, btn) {{
    seciliKategori = kat;
    document.querySelectorAll('.f-btn').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    filtrele();
}}
function filtrele() {{
    const aranan = document.getElementById('aramaKutusu').value.toUpperCase();
    document.querySelectorAll('.hisse-satir').forEach(satir => {{
        const kod = satir.getAttribute('data-hisse');
        const durum = satir.getAttribute('data-durum');
        const yildiz = satir.getAttribute('data-yildiz');
        const alsat = satir.getAttribute('data-alsat');
        const metinUyum = kod.includes(aranan);
        let katUyum = false;
        if (seciliKategori === 'hepsi') katUyum = true;
        else if (seciliKategori === 'alsat') katUyum = (alsat === 'evet');
        else if (seciliKategori === 'yildiz') katUyum = (yildiz === 'evet');
        else katUyum = (durum === seciliKategori);
        satir.style.display = (metinUyum && katUyum) ? '' : 'none';
    }});
}}
</script>
</body>
</html>
"""
    dosya_yolu = os.path.abspath("index.html")
    with open(dosya_yolu, "w", encoding="utf-8") as f:
        f.write(html)
    return dosya_yolu


if __name__ == "__main__":
    try:
        print("1/4 - BIST 100 (XU100) kontrol ediliyor...", flush=True)
        xu100 = bist100_barometre()
        print("2/4 - Tum BIST taraniyor (Ana Liste + Gunluk Al-Sat + Ayri Dip Donus)...", flush=True)
        teknik, dip_liste, taranan = teknik_tarama()
        print("3/4 - KAP haberleri taraniyor...", flush=True)
        kap = kap_tarama()
        yol = html_olustur(teknik, dip_liste, kap, taranan, xu100)
        print("4/4 - Telegram bildirimi kontrol ediliyor...", flush=True)
        telegram_bildirim_gonder(teknik, dip_liste, xu100)
        print(f"Hazir: {yol}", flush=True)
        if os.environ.get("GITHUB_ACTIONS") != "true":
            webbrowser.open("file://" + yol)
    except Exception:
        print("\n--- HATA OLUSTU ---", flush=True)
        traceback.print_exc()
        if os.environ.get("GITHUB_ACTIONS") != "true":
            input("\nKapatmak icin Enter'a basin...")
