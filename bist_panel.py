import os
import html
import time
import warnings
from datetime import datetime
import numpy as np
import pandas as pd
import yfinance as yf
import requests

warnings.filterwarnings("ignore")

# === AYARLAR (GitHub Secrets veya ortam değişkenleri) ===
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()
PANEL_LINK = "https://mtnshn70-cyber.github.io/MTN-FINANS/"
HTML_DOSYA = "index.html"

BIST_HISSELER = [
    "THYAO", "ASELS", "EREGL", "TUPRS", "KCHOL", "SAHOL", "AKBNK", "GARAN", "ISCTR", "YKBNK",
    "BIMAS", "MGROS", "SOKM", "SISE", "FROTO", "TOASO", "DOAS", "TTRAK", "PGSUS", "TAVHL",
    "PETKM", "SASA", "HEKTS", "GUBRF", "KRDMD", "ODAS", "ZOREN",
    "AKSEN", "ALARK", "ENKAI", "ECILC", "ECZYT", "MPARK", "ASTOR", "EUPWR", "GESAN", "KONTR",
    "SMRTG", "CWENE", "ALFAS", "MIATK", "REEDR", "ARDYZ", "FORTE", "ALTNY", "OBAMS", "TNZTP",
    "MERCN", "PAPIL", "SKTAS", "YYLGD", "ELITE", "DARDL", "SELVA", "SURGY", "EKIZ", "FADE",
    "TCELL", "TTKOM", "AEFES", "CCOLA", "ULKER", "ARCLK", "VESBE", "VESTL", "BRSAN", "OTKAR",
    "BFREN", "EGEEN", "KONYA", "CIMSA", "OYAKC", "AKCNS", "BUCIM", "NUHCM", "EKGYO", "ISGYO",
    "TRGYO", "HLGYO", "TKFEN", "GSDHO", "VAKBN", "HALKB", "TSKB", "SKBNK", "ALBRK", "TURSG"
]


def hisse_indir(sembol: str) -> pd.DataFrame:
    ticker = f"{sembol}.IS"
    raw = yf.download(
        ticker,
        period="6mo",
        interval="1d",
        progress=False,
        auto_adjust=False,
        threads=False,
    )
    if raw is None or raw.empty:
        return pd.DataFrame()

    if isinstance(raw.columns, pd.MultiIndex):
        if ticker in raw.columns.get_level_values(-1):
            raw = raw.xs(ticker, axis=1, level=-1)
        else:
            raw.columns = [c[0] for c in raw.columns]

    rename_map = {
        c: str(c).capitalize()
        for c in raw.columns
        if str(c).lower() in {"open", "high", "low", "close", "volume"}
    }
    df = raw.rename(columns=rename_map).copy()
    gerekli = ["Open", "High", "Low", "Close"]
    if not all(c in df.columns for c in gerekli):
        return pd.DataFrame()

    for col in gerekli + (["Volume"] if "Volume" in df.columns else []):
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.dropna(subset=gerekli).reset_index(drop=True)
    if "Volume" not in df.columns:
        df["Volume"] = 0.0
    else:
        df["Volume"] = df["Volume"].fillna(0.0)
    return df


def rsi_wilder(closes: pd.Series, period: int = 14):
    if len(closes) <= period:
        return None
    delta = closes.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    val = rsi.iloc[-1]
    return float(val) if pd.notna(val) else None


def find_swings(df: pd.DataFrame, left: int = 3, right: int = 3):
    highs = df["High"].to_numpy(dtype=float)
    lows = df["Low"].to_numpy(dtype=float)
    swing_highs, swing_lows = [], []

    for i in range(left, len(df) - right):
        if highs[i] == np.max(highs[i - left : i + right + 1]):
            swing_highs.append((i, highs[i]))
        if lows[i] == np.min(lows[i - left : i + right + 1]):
            swing_lows.append((i, lows[i]))
    return swing_highs, swing_lows


def find_bullish_fvg(df: pd.DataFrame, lookback: int = 30):
    start = max(2, len(df) - lookback)
    highs = df["High"].to_numpy(dtype=float)
    lows = df["Low"].to_numpy(dtype=float)

    for i in range(len(df) - 2, start - 1, -1):
        if lows[i] > highs[i - 2]:
            return {
                "idx": i - 1,
                "bottom": float(highs[i - 2]),
                "top": float(lows[i]),
            }
    return None


def pitchfork_median_at(p0, p1, p2, target_idx: int) -> float:
    mid_idx = (p1[0] + p2[0]) / 2.0
    mid_price = (p1[1] + p2[1]) / 2.0
    dx = mid_idx - p0[0]
    if dx == 0:
        return mid_price
    slope = (mid_price - p0[1]) / dx
    return p0[1] + slope * (target_idx - p0[0])


def smart_entry_setup_tara(sembol: str, df: pd.DataFrame, min_rr: float = 1.5):
    if len(df) < 60:
        return None

    swing_highs, swing_lows = find_swings(df, left=3, right=3)
    if len(swing_highs) < 2 or len(swing_lows) < 2:
        return None

    last_idx = len(df) - 1
    close_now = float(df["Close"].iloc[last_idx])
    low_now = float(df["Low"].iloc[last_idx])
    prev_close = float(df["Close"].iloc[last_idx - 1])
    if prev_close <= 0:
        return None
    degisim = ((close_now - prev_close) / prev_close) * 100

    prev_sh_idx, prev_sh_val = swing_highs[-2]
    last_sh_idx, last_sh_val = swing_highs[-1]
    bos_ok = (close_now > prev_sh_val) or (last_sh_idx > prev_sh_idx and close_now >= prev_sh_val * 0.99)

    p2 = swing_lows[-1]
    p1_aday = [sh for sh in swing_highs if sh[0] < p2[0]]
    if not p1_aday:
        return None
    p1 = max(p1_aday, key=lambda x: x[0])

    p0_aday = [sl for sl in swing_lows if sl[0] < p1[0]]
    if not p0_aday:
        return None
    p0 = p0_aday[-1]

    median_now = pitchfork_median_at(p0, p1, p2, last_idx)
    pitchfork_ok = median_now > p0[1] and close_now >= median_now * 0.95

    fvg = find_bullish_fvg(df, lookback=30)
    if not fvg:
        return None

    fvg_retest = (low_now <= fvg["top"] * 1.01) and (close_now >= fvg["bottom"] * 0.98)
    if not (bos_ok and pitchfork_ok and fvg_retest):
        return None

    swing_range = max(last_sh_val - p2[1], close_now * 0.03)
    stop_loss = min(fvg["bottom"], p2[1]) * 0.99
    if stop_loss >= close_now:
        return None

    fib_1272 = p2[1] + swing_range * 1.272
    fib_1414 = p2[1] + swing_range * 1.414
    risk = close_now - stop_loss
    rr = (fib_1272 - close_now) / risk if risk > 0 else 0.0
    if rr < min_rr:
        return None

    return {
        "sembol": sembol,
        "fiyat": round(close_now, 2),
        "degisim": round(degisim, 2),
        "stop": round(stop_loss, 2),
        "tp1": round(fib_1272, 2),
        "tp2": round(fib_1414, 2),
        "rr": round(rr, 2),
        "fvg_aralik": f"{fvg['bottom']:.2f}-{fvg['top']:.2f}",
        "etiket": "Pitchfork + BOS + FVG Retest",
    }


def genel_tarama(sembol: str, df: pd.DataFrame) -> dict:
    closes = df["Close"]
    lows = df["Low"]
    highs = df["High"]
    vols = df["Volume"]

    son = float(closes.iloc[-1])
    onceki = float(closes.iloc[-2])
    if onceki <= 0:
        return {"gunluk_alsat": None, "yildiz": None, "dip_donus": None}

    degisim = ((son - onceki) / onceki) * 100
    sma20 = float(closes.tail(20).mean())
    sma50 = float(closes.tail(50).mean()) if len(closes) >= 50 else sma20
    rsi = rsi_wilder(closes, 14)

    son20_dip = float(lows.tail(20).min())
    son20_tepe = float(highs.tail(20).max())
    hacim_ort = float(vols.tail(20).mean()) if len(vols) >= 20 else 0.0
    hacim_oran = float(vols.iloc[-1]) / hacim_ort if hacim_ort > 0 else 1.0

    stop = round(son20_dip * 0.99, 2)
    risk = max(son - stop, son * 0.01)
    tp1 = round(son + risk * 2.2, 2)
    rr = round((tp1 - son) / risk, 1)

    gunluk_alsat = None
    yildiz = None
    dip_donus = None

    if son > sma20 and degisim >= 1.5 and hacim_oran >= 1.2 and (rsi is None or 45 <= rsi <= 72):
        etiket = "Güçlü (Hacimli)" if hacim_oran >= 1.6 else "Trend Kırılım"
        gunluk_alsat = {
            "sembol": sembol, "fiyat": round(son, 2), "degisim": round(degisim, 2),
            "stop": stop, "tp1": tp1, "rr": rr, "etiket": etiket,
        }

    if son > sma20 and son >= sma50 * 0.98 and (rsi is None or 40 <= rsi <= 68):
        if son20_tepe > son:
            tp_yildiz = round(max(son20_tepe * 1.15, tp1), 2)
            rr_yildiz = round((tp_yildiz - son) / risk, 1)
            if rr_yildiz >= 2.0:
                yildiz = {
                    "sembol": sembol, "fiyat": round(son, 2), "degisim": round(degisim, 2),
                    "stop": stop, "tp1": tp_yildiz, "rr": rr_yildiz, "etiket": "OB / Trend Devam",
                }

    if son <= son20_dip * 1.08 and degisim >= 1.5 and (rsi is None or rsi <= 48):
        dip_donus = {
            "sembol": sembol, "fiyat": round(son, 2), "degisim": round(degisim, 2),
            "dip": round(son20_dip, 2), "etiket": "Dip Kırılımı + Dönüş",
        }

    return {"gunluk_alsat": gunluk_alsat, "yildiz": yildiz, "dip_donus": dip_donus}


def telegram_gonder(mesaj: str):
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        print("Telegram bilgisi eksik, mesaj atlandı.")
        return
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    parcalar = [mesaj[i : i + 3900] for i in range(0, len(mesaj), 3900)]
    for parca in parcalar:
        try:
            r = requests.post(
                url,
                data={
                    "chat_id": TELEGRAM_CHAT_ID,
                    "text": parca,
                    "parse_mode": "HTML",
                    "disable_web_page_preview": True,
                },
                timeout=20,
            )
            if r.status_code != 200:
                requests.post(
                    url,
                    data={
                        "chat_id": TELEGRAM_CHAT_ID,
                        "text": parca,
                        "disable_web_page_preview": True,
                    },
                    timeout=20,
                )
        except Exception as e:
            print("Telegram hatası:", e)


def html_olustur(tarih: str, taranan: int, smart_entries, alsat_list, yildiz_list, dip_list):
    def satir_yap(items, tip):
        if not items:
            return "<tr><td colspan='7' style='color:#94a3b8'>Bugün kriterlere uyan aday bulunamadı.</td></tr>"
        rows = []
        for a in items:
            tv = f"https://tr.tradingview.com/chart/?symbol=BIST:{a['sembol']}"
            deg = f"{a['degisim']:+.2f}%"
            cls = "pos" if a["degisim"] >= 0 else "neg"
            if tip == "smart":
                rows.append(
                    f"<tr><td><a href='{tv}' target='_blank'><b>{a['sembol']}</b></a></td>"
                    f"<td>{a['fiyat']:.2f} TL</td><td class='{cls}'>{deg}</td>"
                    f"<td>{a['stop']:.2f}</td><td>{a['tp1']:.2f} / {a['tp2']:.2f}</td>"
                    f"<td>1:{a['rr']:.1f}</td><td>FVG {html.escape(a['fvg_aralik'])}</td></tr>"
                )
            elif tip == "dip":
                rows.append(
                    f"<tr><td><a href='{tv}' target='_blank'><b>{a['sembol']}</b></a></td>"
                    f"<td>{a['fiyat']:.2f} TL</td><td class='{cls}'>{deg}</td>"
                    f"<td>Dip: {a['dip']:.2f}</td><td colspan='3'>{html.escape(a['etiket'])}</td></tr>"
                )
            else:
                rows.append(
                    f"<tr><td><a href='{tv}' target='_blank'><b>{a['sembol']}</b></a></td>"
                    f"<td>{a['fiyat']:.2f} TL</td><td class='{cls}'>{deg}</td>"
                    f"<td>{a['stop']:.2f}</td><td>{a['tp1']:.2f}</td><td>1:{a['rr']:.1f}</td>"
                    f"<td>{html.escape(a['etiket'])}</td></tr>"
                )
        return "".join(rows)

    html_icerik = f"""<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>MTN Finans Canlı BIST Paneli</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background:#0f172a; color:#f8fafc; margin:0; padding:20px; }}
  h1 {{ margin:0 0 6px; font-size:24px; }}
  .meta {{ color:#94a3b8; font-size:13px; margin-bottom:20px; }}
  .card {{ background:#1e293b; border-radius:12px; padding:16px; margin-bottom:18px; overflow-x:auto; }}
  h2 {{ margin:0 0 12px; font-size:17px; color:#38bdf8; }}
  table {{ width:100%; border-collapse:collapse; font-size:14px; }}
  th, td {{ padding:8px 10px; border-bottom:1px solid #334155; text-align:left; }}
  th {{ color:#cbd5e1; font-weight:600; }}
  a {{ color:#7dd3fc; text-decoration:none; }}
  .pos {{ color:#4ade80; font-weight:600; }}
  .neg {{ color:#f87171; font-weight:600; }}
</style>
</head>
<body>
  <h1>📊 MTN Finans — BIST Tarama Paneli</h1>
  <div class="meta">Son Güncelleme: {html.escape(tarih)} | Başarılı Veri: {taranan}/{len(BIST_HISSELER)} hisse</div>

  <div class="card">
    <h2>🎯 Smart Entry (Pitchfork + BOS + FVG Retest + Fib)</h2>
    <table>
      <tr><th>Hisse</th><th>Fiyat</th><th>Değişim</th><th>Stop</th><th>Fib 1.272 / 1.414</th><th>R/R</th><th>FVG</th></tr>
      {satir_yap(smart_entries, "smart")}
    </table>
  </div>

  <div class="card">
    <h2>❗ Günlük Al-Sat Adayları</h2>
    <table>
      <tr><th>Hisse</th><th>Fiyat</th><th>Değişim</th><th>Stop</th><th>TP1</th><th>R/R</th><th>Yapı</th></tr>
      {satir_yap(alsat_list, "alsat")}
    </table>
  </div>

  <div class="card">
    <h2>🌟 Yıldız Adaylar</h2>
    <table>
      <tr><th>Hisse</th><th>Fiyat</th><th>Değişim</th><th>Stop</th><th>TP1</th><th>R/R</th><th>Yapı</th></tr>
      {satir_yap(yildiz_list, "yildiz")}
    </table>
  </div>

  <div class="card">
    <h2>🧲 Dip Dönüş Adayları</h2>
    <table>
      <tr><th>Hisse</th><th>Fiyat</th><th>Değişim</th><th>Referans</th><th>Durum</th></tr>
      {satir_yap(dip_list, "dip")}
    </table>
  </div>
</body>
</html>"""
    with open(HTML_DOSYA, "w", encoding="utf-8") as f:
        f.write(html_icerik)


def main():
    tarih = datetime.now().strftime("%d.%m.%Y %H:%M")
    smart_entries, alsat_list, yildiz_list, dip_list = [], [], [], []
    basarili = 0

    print(f"Tarama başladı ({len(BIST_HISSELER)} hisse)...")
    for sembol in BIST_HISSELER:
        try:
            df = hisse_indir(sembol)
            if len(df) < 30:
                continue
            basarili += 1

            se = smart_entry_setup_tara(sembol, df, min_rr=1.5)
            if se:
                smart_entries.append(se)

            genel = genel_tarama(sembol, df)
            if genel["gunluk_alsat"]:
                alsat_list.append(genel["gunluk_alsat"])
            if genel["yildiz"]:
                yildiz_list.append(genel["yildiz"])
            if genel["dip_donus"]:
                dip_list.append(genel["dip_donus"])
        except Exception as e:
            print(f"{sembol} atlandı: {e}")
        time.sleep(0.05)

    smart_entries.sort(key=lambda x: x["rr"], reverse=True)
    alsat_list.sort(key=lambda x: x["degisim"], reverse=True)
    yildiz_list.sort(key=lambda x: x["rr"], reverse=True)
    dip_list.sort(key=lambda x: x["degisim"], reverse=True)

    html_olustur(tarih, basarili, smart_entries, alsat_list, yildiz_list, dip_list)

    mesaj = [f"📊 <b>MTN Finans BIST Tarama Özeti</b> ({tarih}) — {basarili}/{len(BIST_HISSELER)}"]

    if smart_entries:
        mesaj.append(f"\n🎯 <b>SMART ENTRY ({len(smart_entries)}):</b>")
        for a in smart_entries[:6]:
            mesaj.append(
                f"• <b>{a['sembol']}</b> {a['fiyat']:.2f} TL ({a['degisim']:+.1f}%) | "
                f"Stop: {a['stop']:.2f} | Fib: {a['tp1']:.2f}/{a['tp2']:.2f} (1:{a['rr']:.1f})"
            )

    if alsat_list:
        mesaj.append(f"\n❗ <b>GÜNLÜK AL-SAT ({len(alsat_list)}):</b>")
        for a in alsat_list[:8]:
            mesaj.append(
                f"• <b>{a['sembol']}</b> {a['fiyat']:.2f} TL ({a['degisim']:+.1f}%) | "
                f"Stop: {a['stop']:.2f} | TP1: {a['tp1']:.2f} (1:{a['rr']:.1f})"
            )

    if yildiz_list:
        mesaj.append(f"\n🌟 <b>YILDIZ ADAYLAR ({len(yildiz_list)}):</b>")
        for a in yildiz_list[:6]:
            mesaj.append(
                f"• <b>{a['sembol']}</b> {a['fiyat']:.2f} TL ({a['degisim']:+.1f}%) | "
                f"Stop: {a['stop']:.2f} | TP1: {a['tp1']:.2f}"
            )

    if dip_list:
        mesaj.append(f"\n🧲 <b>DİP DÖNÜŞ ({len(dip_list)}):</b>")
        for a in dip_list[:5]:
            mesaj.append(
                f"• <b>{a['sembol']}</b> {a['fiyat']:.2f} TL ({a['degisim']:+.1f}%) | Dip: {a['dip']:.2f}"
            )

    mesaj.append(f"\n🔗 <a href='{PANEL_LINK}'>Canlı Paneli Aç</a>")
    telegram_gonder("\n".join(mesaj))
    print(f"Tamamlandı. Başarılı: {basarili}, Smart: {len(smart_entries)}, Al-Sat: {len(alsat_list)}")


if __name__ == "__main__":
    main()
    if os.getenv("GITHUB_ACTIONS") != "true":
        input("Çıkmak için Enter'a bas...")
