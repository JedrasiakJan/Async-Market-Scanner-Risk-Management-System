import pandas as pd
import numpy as np

def oblicz_wskazniki_techniczne(df: pd.DataFrame) -> pd.DataFrame:
    """
    Przyjmuje DataFrame z yfinance i kalkuluje zestaw wskaźników technicznych.
    Modyfikuje przekazany obiekt dodając nowe kolumny.
    """
    close = df['Close']
    
    # 1. Średnie kroczące EMA
    df['ema_50'] = close.ewm(span=50, adjust=False).mean()
    df['ema_200'] = close.ewm(span=200, adjust=False).mean()
    
    # 2. Wskaźnik RSI (okres 14)
    delta = close.diff()
    gain = (delta.where(delta > 0, 0)).ewm(alpha=1/14, adjust=False).mean()
    loss = (-delta.where(delta < 0, 0)).ewm(alpha=1/14, adjust=False).mean()
    rs = gain / np.where(loss == 0, 1e-10, loss)  # Zabezpieczenie przed dzieleniem przez 0
    df['rsi'] = 100 - (100 / (1 + rs))
    
    # 3. Wstęgi Bollingera (Okres 20, odchylenie standardowe 2)
    sma_20 = close.rolling(window=20).mean()
    std_20 = close.rolling(window=20).std()
    df['bb_upper'] = sma_20 + (std_20 * 2)
    df['bb_lower'] = sma_20 - (std_20 * 2)
    
    # 4. MACD (12, 26, 9)
    ema_12 = close.ewm(span=12, adjust=False).mean()
    ema_26 = close.ewm(span=26, adjust=False).mean()
    df['macd_line'] = ema_12 - ema_26
    df['macd_signal'] = df['macd_line'].ewm(span=9, adjust=False).mean()
    
    return df

def oblicz_drawdown(aktualna_cena: float, historia_cen: list) -> float:
    """Zachowujemy starą funkcję drawdown dla kompatybilności wstecznej"""
    if not historia_cen:
        return 0.0
    maksimum = max(historia_cen)
    if maksimum <= 0:
        return 0.0
    if aktualna_cena >= maksimum:
        return 0.0
    return round(((maksimum - aktualna_cena) / maksimum) * 100, 2)