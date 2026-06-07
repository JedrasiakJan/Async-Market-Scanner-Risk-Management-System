import yfinance as yf
import pandas as pd

def pobierz_historie_startowa(ticker_symbol: str) -> pd.DataFrame:
    """
    Pobiera dane historyczne z Yahoo Finance na start.
    """
    print(f"[MarketData] Pobieram dane historyczne dla {ticker_symbol}...")
    ticker = yf.Ticker(ticker_symbol)
    historia = ticker.history(period="1mo", interval="1d")
    if historia.empty:
        raise ValueError(f"Nie znaleziono danych dla symbolu: {ticker_symbol}")
    return historia[['Close', 'Volume']]


def pobierz_najnowsza_cene(ticker_symbol: str) -> dict:
    """
    Pobiera najbardziej aktualną cenę i wolumen z ostatniego interwału.
    Ta funkcja jest wymagana przez scheduler!
    """
    ticker = yf.Ticker(ticker_symbol)
    
    # Pobieramy dane z 1 dnia w interwale 5-minutowym, by mieć pewność, że złapiemy ostatni ruch
    dane_live = ticker.history(period="1d", interval="5m")
    
    if dane_live.empty:
        raise ValueError(f"Nie udało się pobrać danych live dla {ticker_symbol}")
    
    # Wyciągamy ostatni (najnowszy) wiersz
    ostatni_wiersz = dane_live.iloc[-1]
    
    return {
        "timestamp": dane_live.index[-1],
        "cena": float(ostatni_wiersz["Close"]),
        "wolumen": int(ostatni_wiersz["Volume"])
    }