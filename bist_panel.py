// === SADECE BU 4 SATIRI DOLDUR ===
const TELEGRAM_TOKEN = "9067815249:AAHISH6Tl6uhtdFETtw85Tevu2yYSpllcBg4";
const ADMIN_CHAT_ID = "1686069380"; // Sadece /tara ve /takip yetkisi sende kalir
const GITHUB_TOKEN = "BURAYA_GHP_ILE_BASLAYAN_GITHUB_TOKENIN";
const WEB_APP_URL = "BURAYA_MEVCUT_WEB_APP_URL_LINKIN";
// =================================

const TAKIP_LISTESI = ["THYAO", "ASELS", "EREGL", "TUPRS", "KCHOL"];

const GITHUB_USER = "mtnshn70-cyber";
const GITHUB_REPO = "MTN-FINANS";
const WORKFLOW_FILE = "guncelle.yml";
const PANEL_LINK = "https://mtnshn70-cyber.github.io/MTN-FINANS/";

function doPost(e) {
  try {
    const veri = JSON.parse(e.postData.contents);
    if (!veri.message || !veri.message.text) return;

    const gelenChatId = String(veri.message.chat.id);
    const metin = veri.message.text.trim();
    const komut = metin.toLowerCase();

    if (komut === "/start" || komut === "/yardim") {
      let metinYardim =
        "🤖 <b>MTN Finans BIST Botu</b>\n\n" +
        "• <b>THYAO</b> veya <b>/THYAO</b> — Fiyat, değişim, SMA20, RSI, MACD, Hacim, ATR ve Stop getirir\n" +
        "• <b>/panel</b> — Canlı BIST tarama panelini açar";
      if (gelenChatId === String(ADMIN_CHAT_ID)) {
        metinYardim += "\n• <b>/takip</b> — Takip listenin özetini getirir\n• <b>/tara</b> — Tüm BIST taramasını başlatır";
      }
      mesajGonder(gelenChatId, metinYardim);
      return;
    }

    if (komut === "/takip" || komut === "takip") {
      if (gelenChatId !== String(ADMIN_CHAT_ID)) {
        mesajGonder(gelenChatId, "⛔ Takip listesi komutu sadece yöneticidedir.");
        return;
      }
      takipOzetiGonder(gelenChatId);
      return;
    }

    if (komut === "/tara" || komut === "tara") {
      if (gelenChatId !== String(ADMIN_CHAT_ID)) {
        mesajGonder(gelenChatId, "⛔ Toplu tarama başlatma yetkisi sadece yöneticidedir. Canlı sonuçlar için <b>/panel</b> yazabilirsin.");
        return;
      }
      githubTaramaBaslat(gelenChatId);
      return;
    }

    if (komut === "/panel" || komut === "panel") {
      mesajGonder(gelenChatId, "🔗 <a href='" + PANEL_LINK + "'>MTN Finans Canlı Paneli Aç</a>");
      return;
    }

    const kod = metin.replace("/", "").toUpperCase().replace(/[^A-Z0-9]/g, "");
    if (kod.length >= 3 && kod.length <= 6) {
      hisseSorgula(gelenChatId, kod);
    } else {
      mesajGonder(gelenChatId, "❓ Geçersiz komut. Örnek: <b>THYAO</b> veya <b>/panel</b>");
    }
  } catch (err) {
    // Sessiz hata korumasi
  }
}

function emaSerisi(dizi, periyot) {
  if (!dizi || dizi.length === 0) return [];
  const k = 2 / (periyot + 1);
  const sonuc = [dizi[0]];
  for (let i = 1; i < dizi.length; i++) {
    sonuc.push(dizi[i] * k + sonuc[i - 1] * (1 - k));
  }
  return sonuc;
}

function rsiWilderSon(dizi, periyot = 14) {
  if (!dizi || dizi.length <= periyot) return null;
  const alpha = 1 / periyot;
  let avgGain = 0;
  let avgLoss = 0;

  for (let i = 1; i <= periyot; i++) {
    const fark = dizi[i] - dizi[i - 1];
    avgGain += fark > 0 ? fark : 0;
    avgLoss += fark < 0 ? -fark : 0;
  }
  avgGain /= periyot;
  avgLoss /= periyot;

  for (let i = periyot + 1; i < dizi.length; i++) {
    const fark = dizi[i] - dizi[i - 1];
    const gain = fark > 0 ? fark : 0;
    const loss = fark < 0 ? -fark : 0;
    avgGain = avgGain * (1 - alpha) + gain * alpha;
    avgLoss = avgLoss * (1 - alpha) + loss * alpha;
  }

  if (avgLoss === 0) return 100;
  const rs = avgGain / avgLoss;
  return 100 - (100 / (1 + rs));
}

function macdAnaliz(dizi) {
  if (!dizi || dizi.length < 35) return null;
  const ema12 = emaSerisi(dizi, 12);
  const ema26 = emaSerisi(dizi, 26);
  const macdLine = ema12.map((v, i) => v - ema26[i]);
  const signalLine = emaSerisi(macdLine, 9);

  const n = macdLine.length;
  const mSon = macdLine[n - 1];
  const sSon = signalLine[n - 1];
  const mOnc = macdLine[n - 2];
  const sOnc = signalLine[n - 2];

  let durum = "Zayıf";
  if (mOnc <= sOnc && mSon > sSon) durum = "AL Kesişimi";
  else if (mSon > sSon) durum = "Pozitif";

  return {
    durum,
    hist: mSon - sSon
  };
}

function atrYuzdeHesapla(highs, lows, closes, periyot = 14) {
  const n = Math.min(highs.length, lows.length, closes.length);
  if (n < periyot + 1) return null;

  const trSerisi = [];
  for (let i = 1; i < n; i++) {
    const h = highs[i];
    const l = lows[i];
    const pClose = closes[i - 1];
    if (h === null || l === null || pClose === null || pClose <= 0) continue;
    const tr = Math.max(h - l, Math.abs(h - pClose), Math.abs(l - pClose));
    trSerisi.push(tr / pClose);
  }
  if (trSerisi.length < periyot) return null;

  const sonDilim = trSerisi.slice(-periyot);
  const ort = sonDilim.reduce((a, b) => a + b, 0) / sonDilim.length;
  return ort * 100;
}

function hisseVerisiCek(kod) {
  const url = `https://query1.finance.yahoo.com/v8/finance/chart/${kod}.IS?range=6mo&interval=1d`;
  const res = UrlFetchApp.fetch(url, { muteHttpExceptions: true });
  const json = JSON.parse(res.getContentText());

  if (!json.chart || !json.chart.result || json.chart.result.length === 0) {
    return null;
  }

  const r = json.chart.result[0];
  const q = r.indicators.quote[0];
  const closes = (q.close || []).filter(x => x !== null);
  const lows = (q.low || []).filter(x => x !== null);
  const highs = (q.high || []).filter(x => x !== null);
  const volumes = (q.volume || []).filter(x => x !== null);

  if (closes.length < 20) return null;

  const son = closes[closes.length - 1];
  const onceki = closes[closes.length - 2];
  const degisim = ((son - onceki) / onceki) * 100;

  const son20 = closes.slice(-20);
  const sma20 = son20.reduce((a, b) => a + b, 0) / son20.length;
  const stopRef = Math.min(...lows.slice(-20)) * 0.99;

  const rsi = rsiWilderSon(closes, 14);
  const macd = macdAnaliz(closes);
  const atrPct = atrYuzdeHesapla(highs, lows, closes, 14);

  let hacimOrani = null;
  if (volumes.length >= 20) {
    const sonHacim = volumes[volumes.length - 1];
    const ortHacim20 = volumes.slice(-20).reduce((a, b) => a + b, 0) / 20;
    if (ortHacim20 > 0) hacimOrani = sonHacim / ortHacim20;
  }

  return { kod, son, degisim, sma20, stopRef, rsi, macd, atrPct, hacimOrani };
}

function takipOzetiGonder(hedefChatId) {
  if (!TAKIP_LISTESI || TAKIP_LISTESI.length === 0) {
    mesajGonder(hedefChatId, "ℹ️ Takip listesi boş.");
    return;
  }

  const satirlar = ["📌 <b>Takip Listesi Özeti</b>\n"];
  for (let i = 0; i < TAKIP_LISTESI.length; i++) {
    const kod = TAKIP_LISTESI[i].toUpperCase();
    try {
      const v = hisseVerisiCek(kod);
      if (!v) {
        satirlar.push(`• <b>${kod}</b>: Veri yok`);
        continue;
      }
      const ikon = v.degisim >= 0 ? "🟢" : "🔴";
      const rsiStr = v.rsi !== null ? v.rsi.toFixed(1) : "-";
      const macdStr = v.macd ? v.macd.durum : "-";
      const hacimStr = v.hacimOrani !== null ? `${v.hacimOrani.toFixed(2)}x` : "-";
      satirlar.push(
        `${ikon} <b>${kod}</b> ${v.son.toFixed(2)} (${v.degisim >= 0 ? "+" : ""}${v.degisim.toFixed(2)}%) | ` +
        `RSI ${rsiStr} | ${macdStr} | Hacim ${hacimStr} | Stop ${v.stopRef.toFixed(2)}`
      );
    } catch (e) {
      satirlar.push(`• <b>${kod}</b>: Hata`);
    }
  }
  mesajGonder(hedefChatId, satirlar.join("\n"));
}

function githubTaramaBaslat(hedefChatId) {
  const url = `https://api.github.com/repos/${GITHUB_USER}/${GITHUB_REPO}/actions/workflows/${WORKFLOW_FILE}/dispatches`;
  const options = {
    method: "post",
    headers: {
      "Authorization": "Bearer " + GITHUB_TOKEN,
      "Accept": "application/vnd.github+json",
      "X-GitHub-Api-Version": "2022-11-28"
    },
    contentType: "application/json",
    payload: JSON.stringify({ ref: "main" }),
    muteHttpExceptions: true
  };

  const res = UrlFetchApp.fetch(url, options);
  if (res.getResponseCode() === 204) {
    mesajGonder(hedefChatId, "⏳ <b>Tam BIST taraması başlatıldı!</b>\n1-2 dakika içinde güncel sonuçlar düşecek.");
  } else {
    mesajGonder(hedefChatId, "❌ GitHub başlatılamadı (Hata: " + res.getResponseCode() + ").");
  }
}

function hisseSorgula(hedefChatId, kod) {
  try {
    const v = hisseVerisiCek(kod);
    if (!v) {
      mesajGonder(hedefChatId, "❌ <b>" + kod + "</b> bulunamadı veya yeterli veri yok.");
      return;
    }

    const rsiMetin = v.rsi !== null ? v.rsi.toFixed(1) : "-";
    const rsiNot = v.rsi === null ? "" : (v.rsi >= 70 ? " (Aşırı Alım)" : (v.rsi <= 30 ? " (Aşırı Satım)" : ""));

    const macdMetin = v.macd ? `${v.macd.durum} (${v.macd.hist >= 0 ? "+" : ""}${v.macd.hist.toFixed(2)})` : "-";
    const hacimMetin = v.hacimOrani !== null ? `${v.hacimOrani.toFixed(2)}x` : "-";
    const atrMetin = v.atrPct !== null ? `%${v.atrPct.toFixed(1)}` : "-";

    const yonIkon = v.degisim >= 0 ? "🟢" : "🔴";
    const trendDurum = v.son > v.sma20 ? "SMA20 Üstü (Pozitif)" : "SMA20 Altı (Zayıf)";

    const tvLink = `https://tr.tradingview.com/chart/?symbol=BIST:${kod}`;
    mesajGonder(
      hedefChatId,
      `${yonIkon} <b>${kod}</b> — <b>${v.son.toFixed(2)} TL</b> (${v.degisim >= 0 ? "+" : ""}${v.degisim.toFixed(2)}%)\n` +
      `📊 <b>Trend:</b> ${trendDurum} (SMA20: ${v.sma20.toFixed(2)})\n` +
      `📉 <b>RSI(14):</b> ${rsiMetin}${rsiNot} | <b>MACD:</b> ${macdMetin}\n` +
      `📦 <b>Hacim (20G):</b> ${hacimMetin} | <b>ATR(14):</b> ${atrMetin}\n` +
      `🛑 <b>20G Dip Stop Ref:</b> ${v.stopRef.toFixed(2)} TL\n` +
      `📈 <a href='${tvLink}'>TradingView'da Aç</a>`
    );
  } catch (e) {
    mesajGonder(hedefChatId, "❌ <b>" + kod + "</b> verisi çekilemedi.");
  }
}

function mesajGonder(hedefChatId, metin) {
  const url = `https://api.telegram.org/bot${TELEGRAM_TOKEN}/sendMessage`;
  UrlFetchApp.fetch(url, {
    method: "post",
    payload: {
      chat_id: String(hedefChatId),
      text: metin,
      parse_mode: "HTML",
      disable_web_page_preview: true
    },
    muteHttpExceptions: true
  });
}

function webhookKur() {
  if (!WEB_APP_URL) {
    Logger.log("HATA: WEB_APP_URL bos!");
    return;
  }
  const url = `https://api.telegram.org/bot${TELEGRAM_TOKEN}/setWebhook?url=${encodeURIComponent(WEB_APP_URL)}`;
  const res = UrlFetchApp.fetch(url);
  Logger.log(res.getContentText());
}
