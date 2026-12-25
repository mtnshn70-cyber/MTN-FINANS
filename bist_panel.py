import datetime
import html as html_lib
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


def tr_kucuk(metin):
    """Turkce buyuk I ve i harflerini dogru kucultur."""
    return metin.replace("\u0130", "i").replace("I", "\u0131").lower()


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
            durum, renk = "Yükselişte Düzeltme (SMA20 Üstü)", "#e3b04b"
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


def wyckoff_kontrol(df, fiyat, degisim, hacim_orani):
    """
    Wyckoff Akümülasyon (A-B-C-D Fazları):
    1) Wyckoff Sarsıntı (C / Spring): Yatay B fazı desteğinin altına tuzak sarkma + yeşil dönüş.
    2) Wyckoff Kırılım (D / AR Üstü): Yatay B fazı (AR) tavanının hacimli yukarı kırılımı.
    """
    if len(df) < 75:
        return None

    # A Fazı öncesi belirgin düşüş kontrolü (ilk dönem tepesi, B fazı tavanından en az %12 yüksek olmalı)
    onceki_bolge = df.iloc[-85:-35] if len(df) >= 85 else df.iloc[:-35]
    b_fazi = df.iloc[-35:-4]  # Yatay akümülasyon (B Fazı)

    if len(onceki_bolge) < 10 or len(b_fazi) < 20:
        return None

    eski_tepe = float(onceki_bolge["High"].max())
    ar_tavan = float(b_fazi["High"].max())   # AR / B Fazı direnci
    sc_dip = float(b_fazi["Low"].min())      # SC / B Fazı desteği

    if sc_dip <= 0 or ar_tavan <= sc_dip:
        return None

    # Yatay bant yüksekliği %8 ile %32 arasında olmalı (gerçek akümülasyon kutusu)
    bant_yukseklik = ((ar_tavan - sc_dip) / sc_dip) * 100
    dusus_oncesi = eski_tepe >= ar_tavan * 1.12
    if not (dusus_oncesi and 8.0 <= bant_yukseklik <= 32.0):
        return None

    son_mum = df.iloc[-1]
    son4 = df.iloc[-4:]
    yesil_mum = float(son_mum["Close"]) > float(son_mum["Open"])

    # 1) WYCKOFF SARSINTI (C Fazı / Spring - TS):
    # Son 4 günde B fazı desteğinin (sc_dip) altına sarkıp bugün tekrar sc_dip üzerinde yeşil kapanış
    sarkma_var = float(son4["Low"].min()) < sc_dip * 0.99
    icine_dondu = (fiyat >= sc_dip * 1.005) and (fiyat <= sc_dip * 1.08) and yesil_mum and (degisim > 0)
    if sarkma_var and icine_dondu:
        return "Wyckoff Sarsıntı (C)"

    # 2) WYCKOFF KIRILIM (D Fazı / AR Üstü Kapanış):
    # Önceki kapanış AR tavanı civarında/altında, bugün AR tavanı üzerinde hacimli kapanış
    onceki_kapanis = float(df["Close"].iloc[-2])
    ar_kirilimi = (
        (fiyat > ar_tavan)
        and (fiyat <= ar_tavan * 1.07)
        and (onceki_kapanis <= ar_tavan * 1.02)
        and yesil_mum
        and (hacim_orani >= 1.20)
    )
    if ar_kirilimi:
        return "Wyckoff Kırılım (D)"

    return None


def cekic_teyit_kontrol(df):
    """Düşüş dibinde Çekiç (Hammer) + Ertesi gün zirve üstü yeşil teyit mumu."""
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
    """İkili Dip (W) + Boyun Çizgisi Kırılımı."""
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
    wyckoff_sonuc = wyckoff_kontrol(df, fiyat, degisim, hacim_orani)
    if wyckoff_sonuc:
        return wyckoff_sonuc, "wyckoff"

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
        veri = df.tail(75).copy()
        veri["SMA20"] = df["Close"].rolling(20).mean().tail(75)
        veri["SMA50"] = df["Close"].rolling(50).mean().tail(75)

        plt.style.use("dark_background")
        fig, (ax1, ax2) = plt.subplots(
            2, 1, figsize=(7.5, 4.6), gridspec_kw={"height_ratios": [3, 1]}, sharex=True
        )
        fig.patch.set_facecolor("#0c1824")
        ax1.set_facecolor("#14263a")
        ax2.set_facecolor("#14263a")

        ax1.plot(veri.index, veri["Close"], color="#6cc4ff", linewidth=1.8, label="Kapanış")
        ax1.plot(veri.index, veri["SMA20"], color="#e3b04b", linewidth=1.2, linestyle="--", label="SMA20")
        ax1.plot(veri.index, veri["SMA50"], color="#f43f5e", linewidth=1.2, linestyle="-.", label="SMA50")
        ax1.set_title(f"{hisse_kodu} - Son 3.5 Ay (Fiyat / SMA20 / SMA50)", color="#f8fafc", fontsize=11, pad=8)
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
    hatali = []
    paket_boyutu = 50
    toplam = len(semboller)

    print(f"   Toplam {toplam} hisse 50'şerli paketlerle taranıyor...")

    for baslangic in range(0, toplam, paket_boyutu):
        paket = semboller[baslangic:baslangic + paket_boyutu]
        print(f"   Paket taranıyor: {baslangic + 1} - {min(baslangic + paket_boyutu, toplam)} / {toplam}")
        try:
            veriler = yf.download(
                paket, period="6mo", interval="1d", group_by="ticker",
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
                    ort_hacim_20 = float(df["Volume"].iloc[-21:-1].mean())
                    hacim_orani = hacim / ort_hacim_20 if ort_hacim_20 > 0 else 0

                    sma20 = float(df["Close"].tail(20).mean())
                    sma50 = float(df["Close"].tail(50).mean()) if len(df) >= 50 else sma20
                    dip_45 = float(df["Low"].tail(45).min())
                    dip_uzaklik = ((fiyat - dip_45) / dip_45) * 100 if dip_45 > 0 else 0

                    durum, durum_sinif = formasyon_bul(df, fiyat, degisim, sma20, sma50, hacim_orani)
                    if durum_sinif == "no":
                        continue

                    rsi_val, macd_durum, macd_sinif = rsi_ve_macd_hesapla(df["Close"])

                    yildiz_aday = (
                        durum_sinif in ("wyckoff", "cekic", "ikilidip", "ok", "tobo")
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
                except Exception as e:
                    hatali.append(f"{kod}: {e}")
                    continue
        except Exception as e:
            print(f"   UYARI: paket atlandi: {e}")
            continue

    if hatali:
        print(f"   UYARI: {len(hatali)} hisse hata verdi. Ilk 5: {hatali[:5]}")

    sira = {"wyckoff": 7, "cekic": 6, "ikilidip": 5, "tobo": 4, "ok": 3, "retest": 2, "warn": 1}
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
            if any(k in tr_kucuk(baslik) for k in ANAHTAR_KELIMELER):
                bulunanlar.append({"baslik": baslik, "tarih": tarih, "link": link})
    except Exception:
        pass
    return bulunanlar[:25]


def html_olustur(teknik_liste, kap_liste, taranan_sayi, xu100):
    zaman = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=3))).strftime("%d.%m.%Y %H:%M")
    varsayilan = teknik_liste[0] if teknik_liste else {"hisse": "THYAO", "grafik": ""}
    yildiz_sayisi = sum(1 for s in teknik_liste if s["yildiz"])
    wyckoff_sayisi = sum(1 for s in teknik_liste if s["durum_sinif"] == "wyckoff")

    satirlar_html = ""
    for s in teknik_liste:
        renk = "#4ade80" if s["degisim"] > 0 else ("#f87171" if s["degisim"] < 0 else "#94a3b8")
        rsi_renk = "#f87171" if s["rsi"] >= 70 else ("#4ade80" if 45 <= s["rsi"] <= 68 else "#94a3b8")
        yildiz_flag = "evet" if s["yildiz"] else "hayir"
        satir_class = "hisse-satir yildiz-row" if s["yildiz"] else "hisse-satir"
        yildiz_rozet = '<span class="star-tag" title="Yıldız Aday">⭐</span> ' if s["yildiz"] else ""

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
            <a href="{html_lib.escape(k['link'])}" target="_blank">{html_lib.escape(k['baslik'])}</a>
            <div class="kap-date">{k['tarih']}</div>
        </div>
        """
    if not kap_html:
        kap_html = "<p>Son 24 saatte filtreye takılan haber bulunamadı.</p>"

    xu_metin = f"XU100: {xu100['fiyat']:.0f} ({xu100['degisim']:+.2f}%) — {xu100['durum']}" if xu100["fiyat"] > 0 else "XU100: Veri Alınamadı"

    isi_html = ""
    for s in sorted(teknik_liste, key=lambda x: x["degisim"], reverse=True):
        d = s["degisim"]
        zemin = "#3d5268" if d == 0 else ("#137a5a" if d >= 3 else "#1d5c50" if d > 0 else "#a8323f" if d <= -3 else "#71343f")
        isi_html += f"""<button style="background:{zemin}" onclick="isiSec('{s['hisse']}')">{s['hisse']}<small>{d:+.1f}%</small></button>"""

    html = f"""<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="UTF-8">
<title>MTN FİNANS — Tüm BIST Tarayıcı</title>
<style>
@import url('https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@75..125,400..800&display=swap');
*{{box-sizing:border-box}}
body{{margin:0;padding:24px;background:#0c1824;color:#e8eef4;font-family:Archivo,'Segoe UI',sans-serif;font-variant-numeric:tabular-nums}}
.container{{max-width:1620px;margin:auto}}
.header{{display:flex;justify-content:space-between;align-items:flex-end;flex-wrap:wrap;gap:12px;margin-bottom:18px}}
.header h1{{margin:0 0 4px;font-size:38px;font-weight:800;font-stretch:125%;letter-spacing:-.02em}}
.barometre{{border-left:4px solid {xu100['renk']};background:#14263a;padding:12px 18px;font-size:16px;font-weight:700}}
.isi{{display:grid;grid-template-columns:repeat(auto-fill,minmax(76px,1fr));gap:2px;margin-bottom:18px}}
.isi button{{border:0;color:#fff;padding:8px 2px;font:700 12px Archivo,sans-serif;cursor:pointer}}
.isi small{{display:block;font-weight:400}}
.isi button:hover,button:focus-visible,th:hover{{outline:2px solid #e3b04b}}
.grid{{display:grid;grid-template-columns:1.2fr 1fr;gap:18px;align-items:start}}
.card{{background:#14263a;border:1px solid #24405c;border-radius:6px;padding:16px;margin-bottom:18px}}
.grid .card:last-child{{position:sticky;top:12px}}
.card h2{{margin:0 0 12px;font-size:17px;display:flex;justify-content:space-between;align-items:center;gap:8px}}
.filter-bar{{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:12px}}
.search-input,.f-btn{{background:#0c1824;border:1px solid #24405c;color:#e8eef4;padding:7px 11px;border-radius:4px;font:600 12px Archivo,sans-serif;cursor:pointer}}
.f-btn.active{{background:#e3b04b;border-color:#e3b04b;color:#0c1824}}
.table-wrap{{max-height:640px;overflow:auto}}
table{{width:100%;border-collapse:collapse;font-size:13px}}
th,td{{padding:10px 7px;text-align:left;border-bottom:1px solid #24405c}}
th{{position:sticky;top:0;background:#14263a;color:#93a9bf;cursor:pointer}}
tbody tr:hover,tr.secili{{background:#1d3650}}
tr.secili td:first-child{{box-shadow:inset 3px 0 #e3b04b}}
.ticker{{font-size:14px;font-weight:800}}
.badge{{padding:3px 8px;border-radius:3px;font-size:11px;font-weight:700;white-space:nowrap;border:1px solid currentColor}}
.wyckoff{{color:#f08ac0}}.cekic{{color:#ff9f5a}}.ikilidip{{color:#4fd8c4}}.tobo{{color:#6cc4ff}}.ok{{color:#2fbf8f}}.retest{{color:#bd9cf5}}.warn{{color:#e3b04b}}.no{{color:#e5606b}}
.chart-box img{{width:100%;border-radius:4px}}
.tv-btn{{background:#e3b04b;color:#0c1824;text-decoration:none;font-size:12px;padding:7px 12px;border-radius:4px}}
.kap-item{{padding:10px 0;border-bottom:1px solid #24405c}}
.kap-item a{{color:#e8eef4;text-decoration:none}}.kap-item a:hover{{color:#e3b04b}}
.kap-date{{color:#93a9bf;font-size:11px;margin-top:3px}}
@media(max-width:1100px){{.grid{{grid-template-columns:1fr}}.grid .card:last-child{{position:static}}body{{padding:12px}}}}
</style>
</head>
<body>
<div class="container">
    <div class="header">
        <div>
            <h1>MTN Finans</h1>
            <span style="color:#94a3b8; font-size:12px;">Son Güncelleme: {zaman} | {taranan_sayi} hisse tarandı, {len(teknik_liste)} sinyal ({yildiz_sayisi} ⭐ Yıldız Aday)</span>
        </div>
        <div class="barometre">{xu_metin}</div>
    </div>

    <div class="isi">{isi_html}</div>

    <div class="grid">
        <div class="card">
            <h2><span>🔥 Tüm BIST Sinyalleri (Wyckoff + RSI & MACD Onaylı)</span></h2>
            <div class="filter-bar">
                <input type="text" id="aramaKutusu" class="search-input" placeholder="Hisse ara..." onkeyup="filtrele()">
                <button class="f-btn star-btn" onclick="kategoriSec('yildiz', this)">⭐ Yıldız Aday ({yildiz_sayisi})</button>
                <button class="f-btn wyckoff-btn" onclick="kategoriSec('wyckoff', this)">Wyckoff ({wyckoff_sayisi})</button>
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
        <h2>📰 Son 24 Saat — KAP ile İlgili Haberler - Google News ({len(kap_liste)} adet)</h2>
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

const govde=document.querySelector('tbody');
function sec(tr){{document.querySelectorAll('tr.secili').forEach(x=>x.classList.remove('secili'));tr.classList.add('secili');tr.click();tr.scrollIntoView({{block:'nearest'}});}}
govde.addEventListener('click',e=>{{const t=e.target.closest('tr');document.querySelectorAll('tr.secili').forEach(x=>x.classList.remove('secili'));t.classList.add('secili');}});
function isiSec(k){{kategoriSec('hepsi',document.querySelector('[onclick*=hepsi]'));document.getElementById('aramaKutusu').value='';filtrele();sec(document.querySelector('tr[data-hisse="'+k+'"]'));}}
document.addEventListener('keydown',e=>{{if(e.key!=='ArrowDown'&&e.key!=='ArrowUp')return;const l=[...govde.rows].filter(r=>r.style.display!=='none');if(!l.length)return;e.preventDefault();const i=l.findIndex(r=>r.classList.contains('secili'));sec(l[Math.max(0,Math.min(l.length-1,i+(e.key==='ArrowDown'?1:-1)))]);}});
document.querySelectorAll('th').forEach((th,i)=>{{let yon=-1;th.onclick=()=>{{yon=-yon;const v=r=>r.cells[i].innerText.replace(/[^A-Z0-9.+-]/g,'');[...govde.rows].sort((a,b)=>yon*v(a).localeCompare(v(b),'tr',{{numeric:true}})).sort((a,b)=>{{const x=parseFloat(v(a)),y=parseFloat(v(b));return isNaN(x)||isNaN(y)?0:yon*(x-y)}}).forEach(r=>govde.appendChild(r));}}}});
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
    print("2/3 - Tüm BIST taranıyor (Wyckoff + ⭐ Yıldız Aday + Çekiç + İkili Dip)...")
    teknik, taranan = teknik_tarama()
    print("3/3 - Son 24 saatteki A Sınıfı KAP haberleri taranıyor...")
    kap = kap_tarama()
    if not teknik:
        raise SystemExit("Sinyal/veri yok: eski index.html korundu.")
    yol = html_olustur(teknik, kap, taranan, xu100)
    print(f"Hazır: {yol}")
    if os.environ.get("GITHUB_ACTIONS") != "true":
        webbrowser.open("file://" + yol)
