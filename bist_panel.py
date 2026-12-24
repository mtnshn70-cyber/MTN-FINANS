import datetime
import os
import urllib.parse
import webbrowser
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import requests
from bs4 import BeautifulSoup
import yfinance as yf

# A Sınıfı KAP filtre anahtar kelimeleri
ANAHTAR_KELIMELER = [
    "ihale", "sözleşme", "yeni iş", "geri alım", "temettü",
    "kar payı", "kâr payı", "vbts", "tedbir", "bedelsiz",
    "kapasite", "satın al", "anlaşma", "patent", "onay"
]

GRAFIK_KLASORU = os.path.abspath("mtn_grafikler")
os.makedirs(GRAFIK_KLASORU, exist_ok=True)


def bist100_barometre():
    """BIST 100 (XU100.IS) endeksinin genel piyasa yönünü kontrol eder."""
    try:
        df = yf.download("XU100.IS", period="3mo", interval="1d", progress=False)
        if df.empty or len(df) < 22:
            return {"fiyat": 0, "degisim": 0, "durum": "Veri Alınamadı", "renk": "#94a3b8"}

        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)

        son = float(df["Close"].iloc[-1])
        onceki = float(df["Close"].iloc[-2])
        sma20 = float(df["Close"].tail(20).mean())
        degisim = ((son - onceki) / onceki) * 100

        if son > sma20 and degisim >= 0:
            durum, renk = "Risk İştahı Açık (SMA20 Üstü)", "#4ade80"
        elif son > sma20 and degisim < 0:
            durum, renk = "Yükselişte Düzeltme (SMA20 Üstü)", "#facc15"
        else:
            durum, renk = "Temkinli Ol (SMA20 Altı)", "#f87171"

        return {
            "fiyat": round(son, 0),
            "degisim": round(degisim, 2),
            "durum": durum,
            "renk": renk
        }
    except Exception:
        return {"fiyat": 0, "degisim": 0, "durum": "Veri Alınamadı", "renk": "#94a3b8"}


def tum_bist_sembolleri():
    try:
        url = "https://www.isyatirim.com.tr/tr-tr/analiz/hisse/Sayfalar/default.aspx"
        headers = {"User-Agent": "Mozilla/5.0"}
        r = requests.get(url, headers=headers, timeout=15)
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

    print("   -> Otomatik liste alınamadı, geniş yedek BIST listesi kullanılıyor...")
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
    """14 günlük RSI ve (12, 26, 9) MACD durumunu hesaplar."""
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

    macd_son = float(macd.iloc[-1])
    sinyal_son = float(sinyal.iloc[-1])
    macd_onceki = float(macd.iloc[-2])
    sinyal_onceki = float(sinyal.iloc[-2])

    if macd_onceki <= sinyal_onceki and macd_son > sinyal_son:
        macd_durum, macd_sinif = "AL Kesişimi", "ok"
    elif macd_son > sinyal_son:
        macd_durum, macd_sinif = "Pozitif", "tobo"
    else:
        macd_durum, macd_sinif = "Zayıf", "no"

    return round(son_rsi, 1), macd_durum, macd_sinif


def cekic_teyit_kontrol(df):
    """1. Video Stratejisi: Düşüş dibinde Çekiç (Hammer) + Ertesi gün zirve üstü yeşil teyit mumu."""
    if len(df) < 20:
        return False

    cekic = df.iloc[-2]
    teyit = df.iloc[-1]

    c_open = float(cekic["Open"])
    c_close = float(cekic["Close"])
    c_high = float(cekic["High"])
    c_low = float(cekic["Low"])

    toplam_boy = c_high - c_low
    if toplam_boy <= 0:
        return False

    govde = abs(c_close - c_open)
    alt_fitil = min(c_open, c_close) - c_low
    ust_fitil = c_high - max(c_open, c_close)

    cekic_sarti = (
        alt_fitil >= max(govde * 2.0, toplam_boy * 0.55)
        and ust_fitil <= toplam_boy * 0.15
    )

    son15_dip = float(df["Low"].iloc[-16:-1].min())
    son15_tepe = float(df["High"].iloc[-16:-1].max())
    dusus_dibinde = (c_low <= son15_dip * 1.03) and (son15_tepe > c_low * 1.07)

    t_open = float(teyit["Open"])
    t_close = float(teyit["Close"])
    teyit_sarti = (t_close > t_open) and (t_close > c_high)

    return cekic_sarti and dusus_dibinde and teyit_sarti


def ikili_dip_kontrol(df):
    """2. Video Stratejisi: İkili Dip (W) + Boyun Çizgisi Kırılımı."""
    if len(df) < 45:
        return False

    pencere = df.tail(55).reset_index(drop=True)
    n = len(pencere)
    fiyat = float(pencere["Close"].iloc[-1])
    onceki_kapanis = float(pencere["Close"].iloc[-2])

    ilk_yari = pencere.iloc[: n // 2]
    ikinci_yari = pencere.iloc[n // 2 : -1]

    idx1 = int(ilk_yari["Low"].idxmin())
    idx2 = int(ikinci_yari["Low"].idxmin())

    if (idx2 - idx1) < 8:
        return False

    dip1 = float(pencere.loc[idx1, "Low"])
    dip2 = float(pencere.loc[idx2, "Low"])

    if not (dip1 * 0.96 <= dip2 <= dip1 * 1.04):
        return False

    ara_bolge = pencere.iloc[idx1 : idx2 + 1]
    boyun = float(ara_bolge["High"].max())

    if boyun < max(dip1, dip2) * 1.06:
        return False

    return (fiyat >= boyun) and (fiyat <= boyun * 1.06) and (onceki_kapanis <= boyun * 1.02)


def formasyon_bul(df, fiyat, degisim, sma20, sma50, hacim_orani):
    if cekic_teyit_kontrol(df):
        return "Çekiç + Teyit", "cekic"

    if degisim >= 0 and ikili_dip_kontrol(df):
        return "İkili Dip (W)", "ikilidip"

    son60 = df.tail(60)
    dip_60 = float(son60["Low"].min())
    tepe_60 = float(son60["High"].max())
    dip_son20 = float(df["Low"].tail(20).min())
    dip_onceki40 = float(df["Low"].iloc[-60:-20].min()) if len(df) >= 60 else dip_60

    dip_uzaklik = ((fiyat - dip_60) / dip_60) * 100 if dip_60 > 0 else 0
    tepeye_mesafe = ((tepe_60 - fiyat) / tepe_60) * 100 if tepe_60 > 0 else 0

    yukselen_dip = (dip_son20 > dip_onceki40 * 1.03) and (fiyat > sma20) and (tepeye_mesafe < 25)

    if yukselen_dip and degisim >= 0:
        return "TOBO / Zikzak", "tobo"
    if fiyat > sma20 and fiyat > sma50 and hacim_orani >= 1.1 and degisim >= 0:
        return "Güçlü (Hacimli)", "ok"
    if yukselen_dip and (-4.0 <= degisim < 0) and (hacim_orani <= 1.1):
        return "Retest / İzle", "retest"
    if dip_uzaklik >= 8 and hacim_orani >= 1.3 and degisim >= 0:
        return "Dönüş Adayı", "warn"
    return "Ele", "no"


def grafik_ciz(hisse_kodu, df):
    try:
        veri = df.tail(65).copy()
        veri["SMA20"] = df["Close"].rolling(20).mean().tail(65)
        veri["SMA50"] = df["Close"].rolling(50).mean().tail(65)

        plt.style.use("dark_background")
        fig, (ax1, ax2) = plt.subplots(
            2, 1, figsize=(7.5, 4.6), gridspec_kw={"height_ratios": [3, 1]}, sharex=True
        )
        fig.patch.set_facecolor("#0f172a")
        ax1.set_facecolor("#1e293b")
        ax2.set_facecolor("#1e293b")

        ax1.plot(veri.index, veri["Close"], color="#38bdf8", linewidth=1.8, label="Kapanış")
        ax1.plot(veri.index, veri["SMA20"], color="#facc15", linewidth=1.2, linestyle="--", label="SMA20")
        ax1.plot(veri.index, veri["SMA50"], color="#f43f5e", linewidth=1.2, linestyle="-.", label="SMA50")
        ax1.set_title(f"{hisse_kodu} - Son 3 Ay (Fiyat / SMA20 / SMA50)", color="#f8fafc", fontsize=11, pad=8)
        ax1.grid(color="#334155", linestyle=":", linewidth=0.7)
        ax1.legend(loc="upper left", fontsize=8, frameon=False)
        ax1.tick_params(colors="#94a3b8", labelsize=8)

        renkler = [
            "#22c55e" if c >= o else "#ef4444"
            for c, o in zip(veri["Close"], veri["Open"])
        ]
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
    paket_boyutu = 50
    toplam = len(semboller)

    print(f"   Toplam {toplam} hisse 50'şerli paketlerle taranıyor...")

    for baslangic in range(0, toplam, paket_boyutu):
        paket = semboller[baslangic:baslangic + paket_boyutu]
        print(f"   Paket taranıyor: {baslangic + 1} - {min(baslangic + paket_boyutu, toplam)} / {toplam}")
        try:
            veriler = yf.download(
                paket, period="4mo", interval="1d", group_by="ticker",
                progress=False, threads=True
            )
            if veriler.empty:
                continue

            for sembol in paket:
                kod = sembol.replace(".IS", "")
                try:
                    if len(paket) == 1:
                        df = veriler.dropna()
                    else:
                        if sembol not in veriler.columns.levels[0]:
                            continue
                        df = veriler[sembol].dropna()

                    if df.empty or len(df) < 35:
                        continue

                    son = df.iloc[-1]
                    onceki = df.iloc[-2]
                    fiyat = float(son["Close"])
                    if fiyat <= 0:
                        continue

                    degisim = ((fiyat - float(onceki["Close"])) / float(onceki["Close"])) * 100
                    hacim = float(son["Volume"])
                    ort_hacim_20 = float(df["Volume"].tail(20).mean())
                    hacim_orani = hacim / ort_hacim_20 if ort_hacim_20 > 0 else 0

                    sma20 = float(df["Close"].tail(20).mean())
                    sma50 = float(df["Close"].tail(50).mean()) if len(df) >= 50 else sma20
                    dip_45 = float(df["Low"].tail(45).min())
                    dip_uzaklik = ((fiyat - dip_45) / dip_45) * 100 if dip_45 > 0 else 0

                    durum, durum_sinif = formasyon_bul(df, fiyat, degisim, sma20, sma50, hacim_orani)
                    if durum_sinif == "no":
                        continue

                    rsi_val, macd_durum, macd_sinif = rsi_ve_macd_hesapla(df["Close"])

                    # ⭐ YILDIZ ADAY KONTROLÜ (5'li Kusursuz Süzgeç)
                    yildiz_aday = (
                        durum_sinif in ("cekic", "ikilidip", "ok", "tobo")
                        and macd_sinif in ("ok", "tobo")
                        and (45.0 <= rsi_val <= 68.0)
                        and (hacim_orani >= 1.20)
                        and (dip_uzaklik <= 45.0)
                    )

                    sonuclar.append({
                        "hisse": kod,
                        "fiyat": round(fiyat, 2),
                        "degisim": round(degisim, 2),
                        "hacim_orani": round(hacim_orani, 2),
                        "rsi": rsi_val,
                        "macd_durum": macd_durum,
                        "macd_sinif": macd_sinif,
                        "sma20": fiyat > sma20,
                        "sma50": fiyat > sma50,
                        "dip_uzaklik": round(dip_uzaklik, 1),
                        "durum": durum,
                        "durum_sinif": durum_sinif,
                        "yildiz": yildiz_aday,
                        "df": df
                    })
                except Exception:
                    continue
        except Exception:
            continue

    sira = {"cekic": 6, "ikilidip": 5, "tobo": 4, "ok": 3, "retest": 2, "warn": 1}
    # Yıldız adaylar daima en üstte sıralanır
    sonuclar.sort(key=lambda x: (1 if x["yildiz"] else 0, sira.get(x["durum_sinif"], 0), x["hacim_orani"]), reverse=True)

    en_iyiler = sonuclar[:65]
    print(f"   Toplam {len(sonuclar)} temiz sinyal bulundu. En güçlü {len(en_iyiler)} hissenin grafiği çiziliyor...")
    for item in en_iyiler:
        item["grafik"] = grafik_ciz(item["hisse"], item["df"])
        del item["df"]

    return en_iyiler, toplam


def kap_tarama():
    sorgu = urllib.parse.quote('KAP ihale OR sözleşme OR "geri alım" OR temettü OR VBTS OR "yeni iş"')
    rss_url = f"https://news.google.com/rss/search?q={sorgu}+when:1d&hl=tr&gl=TR&ceid=TR:tr"
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

    bulunanlar = []
    try:
        r = requests.get(rss_url, headers=headers, timeout=15)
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


def html_olustur(teknik_liste, kap_liste, taranan_sayi, xu100):
    zaman = datetime.datetime.now().strftime("%d.%m.%Y %H:%M")
    varsayilan = teknik_liste[0] if teknik_liste else {"hisse": "THYAO", "grafik": ""}
    yildiz_sayisi = sum(1 for s in teknik_liste if s["yildiz"])

    satirlar_html = ""
    for s in teknik_liste:
        renk = "#4ade80" if s["degisim"] > 0 else ("#f87171" if s["degisim"] < 0 else "#94a3b8")
        rsi_renk = "#f87171" if s["rsi"] >= 70 else ("#4ade80" if 45 <= s["rsi"] <= 68 else "#94a3b8")
        yildiz_flag = "evet" if s["yildiz"] else "hayir"
        satir_class = "hisse-satir yildiz-row" if s["yildiz"] else "hisse-satir"
        yildiz_rozet = '<span class="star-tag" title="Yıldız Aday: Formasyon + MACD + RSI(45-68) + Hacim 1.2x+">⭐</span> ' if s["yildiz"] else ""

        satirlar_html += f"""
        <tr class="{satir_class}" data-hisse="{s['hisse']}" data-durum="{s['durum_sinif']}" data-yildiz="{yildiz_flag}" onclick="grafikGoster('{s['hisse']}', '{s['grafik']}')" style="cursor:pointer;">
            <td>{yildiz_rozet}<strong class="ticker">{s['hisse']}</strong></td>
            <td><strong>{s['fiyat']:.2f}</strong></td>
            <td style="color:{renk}; font-weight:600;">{s['degisim']:+.2f}%</td>
            <td>{s['hacim_orani']:.2f}x</td>
            <td style="color:{rsi_renk}; font-weight:600;">{s['rsi']:.1f}</td>
            <td><span class="badge {s['macd_sinif']}">{s['macd_durum']}</span></td>
            <td>+{s['dip_uzaklik']:.1f}%</td>
            <td><span class="badge {s['durum_sinif']}">{s['durum']}</span></td>
        </tr>
        """

    kap_html = ""
    for k in kap_liste:
        kap_html += f"""
        <div class="kap-item">
            <a href="{k['link']}" target="_blank">{k['baslik']}</a>
            <div class="kap-date">{k['tarih']}</div>
        </div>
        """
    if not kap_html:
        kap_html = "<p>Son 24 saatte filtreye takılan haber bulunamadı.</p>"

    xu_metin = f"XU100: {xu100['fiyat']:.0f} ({xu100['degisim']:+.2f}%) — {xu100['durum']}" if xu100["fiyat"] > 0 else "XU100: Veri Alınamadı"

    html = f"""<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="UTF-8">
<title>MTN FİNANS — Tüm BIST Tarayıcı</title>
<style>
    * {{ box-sizing: border-box; }}
    body {{ font-family: 'Segoe UI', Arial, sans-serif; background: #0f172a; color: #e2e8f0; margin: 0; padding: 18px; }}
    .container {{ max-width: 1620px; margin: 0 auto; }}
    .header {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; border-bottom: 1px solid #334155; padding-bottom: 12px; flex-wrap: wrap; gap: 10px; }}
    .header h1 {{ margin: 0; font-size: 22px; color: #f8fafc; }}
    .barometre {{ background: #1e293b; border: 1px solid {xu100['renk']}; color: {xu100['renk']}; padding: 6px 12px; border-radius: 8px; font-size: 13px; font-weight: 600; }}
    .filter-bar {{ display: flex; gap: 7px; margin-bottom: 12px; flex-wrap: wrap; align-items: center; }}
    .search-input {{ background: #0f172a; border: 1px solid #475569; color: #f8fafc; padding: 6px 10px; border-radius: 6px; font-size: 13px; width: 125px; text-transform: uppercase; }}
    .f-btn {{ background: #334155; color: #e2e8f0; border: none; padding: 6px 10px; border-radius: 6px; font-size: 12px; font-weight: 600; cursor: pointer; }}
    .f-btn:hover, .f-btn.active {{ background: #0ea5e9; color: #fff; }}
    .f-btn.star-btn {{ background: rgba(234, 179, 8, 0.2); color: #facc15; border: 1px solid #ca8a04; }}
    .f-btn.star-btn.active, .f-btn.star-btn:hover {{ background: #eab308; color: #0f172a; }}
    .grid {{ display: grid; grid-template-columns: 1.2fr 1fr; gap: 18px; align-items: start; }}
        .card {{ background: #1e293b; border-radius: 12px; padding: 16px; margin-bottom: 18px; box-shadow: 0 4px 12px rgba(0,0,0,0.25); }}
    .card h2 {{ margin: 0 0 12px 0; font-size: 16px; color: #38bdf8; border-bottom: 1px solid #334155; padding-bottom: 8px; display: flex; justify-content: space-between; align-items: center; }}
    .table-wrap {{ max-height: 520px; overflow-y: auto; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
    th, td {{ padding: 9px 7px; text-align: left; border-bottom: 1px solid #334155; }}
    th {{ color: #94a3b8; font-weight: 600; position: sticky; top: 0; background: #1e293b; z-index: 1; }}
    tr:hover {{ background: #263349; }}
    tr.yildiz-row {{ background: rgba(234, 179, 8, 0.08); }}
    tr.yildiz-row:hover {{ background: rgba(234, 179, 8, 0.16); }}
    .star-tag {{ font-size: 13px; }}
    .ticker {{ color: #38bdf8; font-weight: 700; }}
    .badge {{ padding: 3px 7px; border-radius: 6px; font-size: 11px; font-weight: 600; white-space: nowrap; }}
    .badge.cekic {{ background: rgba(249, 115, 22, 0.2); color: #fb923c; border: 1px solid #ea580c; }}
    .badge.ikilidip {{ background: rgba(20, 184, 166, 0.2); color: #2dd4bf; border: 1px solid #0d9488; }}
    .badge.tobo {{ background: rgba(56, 189, 248, 0.2); color: #38bdf8; border: 1px solid #0284c7; }}
    .badge.ok {{ background: rgba(22, 163, 74, 0.2); color: #4ade80; }}
    .badge.retest {{ background: rgba(168, 85, 247, 0.2); color: #c084fc; border: 1px solid #9333ea; }}
    .badge.warn {{ background: rgba(234, 179, 8, 0.2); color: #facc15; }}
    .badge.no {{ background: rgba(220, 38, 38, 0.2); color: #f87171; }}
    .chart-box {{ text-align: center; background: #0f172a; border-radius: 8px; padding: 8px; }}
    .chart-box img {{ width: 100%; height: auto; border-radius: 6px; }}
    .tv-btn {{ background: #0ea5e9; color: #fff; text-decoration: none; font-size: 12px; padding: 5px 10px; border-radius: 6px; font-weight: 600; }}
    .tv-btn:hover {{ background: #0284c7; }}
    .kap-item {{ padding: 10px 0; border-bottom: 1px solid #334155; }}
    .kap-item a {{ color: #e2e8f0; text-decoration: none; font-weight: 500; font-size: 14px; }}
    .kap-item a:hover {{ color: #38bdf8; text-decoration: underline; }}
    .kap-date {{ color: #94a3b8; font-size: 11px; margin-top: 3px; }}
    @media (max-width: 1100px) {{ .grid {{ grid-template-columns: 1fr; }} }}
</style>
</head>
<body>
<div class="container">
    <div class="header">
        <div>
            <h1>📊 MTN FİNANS — Tüm BIST Tarayıcı & KAP Paneli</h1>
            <span style="color:#94a3b8; font-size:12px;">Son Güncelleme: {zaman} | {taranan_sayi} hisse tarandı, {len(teknik_liste)} sinyal ({yildiz_sayisi} ⭐ Yıldız Aday)</span>
        </div>
        <div class="barometre">{xu_metin}</div>
    </div>

    <div class="grid">
        <div class="card">
            <h2><span>🔥 Tüm BIST Sinyalleri (RSI & MACD Onaylı)</span></h2>
            <div class="filter-bar">
                <input type="text" id="aramaKutusu" class="search-input" placeholder="Hisse ara..." onkeyup="filtrele()">
                <button class="f-btn star-btn" onclick="kategoriSec('yildiz', this)">⭐ Yıldız Aday ({yildiz_sayisi})</button>
                <button class="f-btn active" onclick="kategoriSec('hepsi', this)">Tümü</button>
                <button class="f-btn" onclick="kategoriSec('cekic', this)">Çekiç + Teyit</button>
                <button class="f-btn" onclick="kategoriSec('ikilidip', this)">İkili Dip (W)</button>
                <button class="f-btn" onclick="kategoriSec('tobo', this)">TOBO / Zikzak</button>
                <button class="f-btn" onclick="kategoriSec('ok', this)">Güçlü</button>
                <button class="f-btn" onclick="kategoriSec('retest', this)">Retest</button>
                <button class="f-btn" onclick="kategoriSec('warn', this)">Dönüş</button>
            </div>
            <div class="table-wrap">
                <table>
                    <thead>
                        <tr>
                            <th>Hisse</th>
                            <th>Fiyat</th>
                            <th>Günlük</th>
                            <th>Hacim/20G</th>
                            <th>RSI(14)</th>
                            <th>MACD</th>
                            <th>45G Dip</th>
                            <th>Sinyal</th>
                        </tr>
                    </thead>
                    <tbody>
                        {satirlar_html}
                    </tbody>
                </table>
            </div>
        </div>

        <div class="card">
            <h2>
                <span id="aktif-baslik">📉 Grafik: {varsayilan['hisse']}</span>
                <a id="tv-dis-link" href="https://tr.tradingview.com/chart/?symbol=BIST:{varsayilan['hisse']}" target="_blank" class="tv-btn">Canlı TradingView'da Aç ↗</a>
            </h2>
            <div class="chart-box">
                <img id="aktif-grafik" src="{varsayilan['grafik']}" alt="Grafik">
            </div>
        </div>
    </div>

    <div class="card">
        <h2>📰 Son 24 Saat — A Sınıfı KAP Haberleri ({len(kap_liste)} adet)</h2>
        {kap_html}
    </div>
</div>

<script>
let seciliKategori = 'hepsi';

function grafikGoster(sembol, imgYolu) {{
    document.getElementById('aktif-baslik').innerText = '📉 Grafik: ' + sembol;
    document.getElementById('tv-dis-link').href = 'https://tr.tradingview.com/chart/?symbol=BIST:' + sembol;
    document.getElementById('aktif-grafik').src = imgYolu;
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
        const metinUyum = kod.includes(aranan);
        let katUyum = false;
        if (seciliKategori === 'hepsi') katUyum = true;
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
    print("1/3 - BIST 100 (XU100) piyasa yönü kontrol ediliyor...")
    xu100 = bist100_barometre()
    print("2/3 - Tüm BIST taranıyor (⭐ Yıldız Aday + Çekiç + İkili Dip + TOBO)...")
    teknik, taranan = teknik_tarama()
    print("3/3 - Son 24 saatteki A Sınıfı KAP haberleri taranıyor...")
    kap = kap_tarama()
    yol = html_olustur(teknik, kap, taranan, xu100)
    print(f"Hazır: {yol}")
    if os.environ.get("GITHUB_ACTIONS") != "true":
        webbrowser.open("file://" + yol)

