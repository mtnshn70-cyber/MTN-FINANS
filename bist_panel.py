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
