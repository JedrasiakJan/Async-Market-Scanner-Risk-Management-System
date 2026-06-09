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


def pobierz_serie_intraday(symbol: str) -> pd.DataFrame:
    """
    Pobiera historyczną serię danych intraday (15m) z ostatnich 30 dni 
    w celu nakarmienia bazy danych i poprawnego wyliczenia wskaźników (np. EMA 200).
    """
    # Zmieniamy period na "1mo" (1 miesiąc), aby mieć pełną historię wstecz
    ticker = yf.Ticker(symbol)
    df = ticker.history(period="1mo", interval="15m")
    
    # Usuwamy puste wiersze, jeśli giełda była zamknięta
    df = df.dropna(subset=["Close"])
    return df