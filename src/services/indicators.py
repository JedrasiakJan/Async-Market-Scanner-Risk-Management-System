from typing import List, Optional
import pandas as pd
import numpy as np

def oblicz_drawdown(aktualna_cena: float, historia_cen: List[float]) -> float:
    """
    Oblicza procentowy spadek aktualnej ceny od najwyższego punktu (szczytu) w podanej historii.
    Zwraca wartość jako dodatni procent (np. 5.5 dla spadku o 5.5%).
    """
    if not historia_cen:
        return 0.0
        
    # Znajdujemy najwyższą cenę w badanym okresie (szczyt)
    szczyt = max(historia_cen)
    
    # Jeśli aktualna cena jest wyższa lub równa szczytowi, spadek wynosi 0%
    if aktualna_cena >= szczyt:
        return 0.0
        
    # Wyliczamy procentowy spadek od szczytu
    drawdown = ((szczyt - aktualna_cena) / szczyt) * 100
    return round(drawdown, 2)


def oblicz_rsi(ceny: List[float], okres: int = 14) -> Optional[float]:
    """
    Oblicza wskaźnik RSI (Relative Strength Index) dla podanego ciągu cen.
    Standardowy okres to 14 punktów danych.
    RSI przyjmuje wartości od 0 do 100.
    """
    # RSI potrzebuje co najmniej okres + 1 punktów danych, aby wyliczyć pierwszą zmianę cen
    if len(ceny) < okres + 1:
        return None
        
    # Konwertujemy listę na obiekt Series z Pandas dla łatwiejszych obliczeń matematycznych
    df = pd.Series(ceny)
    
    # Obliczamy różnice cen między kolejnymi wpisami (aktualna cena - poprzednia cena)
    roznice = df.diff().dropna()
    
    # Rozdzielamy wzrosty (gains) od spadków (losses)
    wzrosty = roznice.clip(lower=0)
    spadki = -roznice.clip(upper=0)
    
    # Wyliczamy pierwszą średnią (Exponential Moving Average) dla wzrostów i spadków
    sredni_wzrost = wzrosty.ewm(com=okres - 1, adjust=False).mean().iloc[-1]
    sredni_spadek = spadki.ewm(com=okres - 1, adjust=False).mean().iloc[-1]
    
    # Zabezpieczenie przed dzieleniem przez zero (gdy cena stała w miejscu)
    if sredni_spadek == 0:
        return 100.0 if sredni_wzrost > 0 else 50.0
        
    # Wyliczamy względną siłę (Relative Strength)
    rs = sredni_wzrost / sredni_spadek
    
    # Ostateczny wzór na RSI
    rsi = 100 - (100 / (1 + rs))
    return round(float(rsi), 2)


def wykryj_anomalie_wolumenu(aktualny_wolumen: int, historia_wolumenu: List[int], prog_mnoznika: float = 2.0) -> bool:
    """
    Sprawdza, czy aktualny wolumen obrotu drastycznie przekracza średnią z historii.
    prog_mnoznika = 2.0 oznacza: "alert, jeśli wolumen jest 2x większy niż średnia".
    """
    if not historia_wolumenu or len(historia_wolumenu) < 5:
        return False
        
    sredni_wolumen = sum(historia_wolumenu) / len(historia_wolumenu)
    
    if sredni_wolumen == 0:
        return False
        
    return aktualny_wolumen >= (sredni_wolumen * prog_mnoznika)


# === SEKRETY TESTOWYCH URUCHOMIEŃ ===
if __name__ == "__main__":
    print("=== TEST WSKAŹNIKÓW MATEMATYCZNYCH ===")
    
    # Symulujemy nagły spadek ceny akcji (np. z 100 USD na 91 USD)
    testowa_historia_cen = [100.0, 99.5, 101.0, 102.0, 98.0, 95.0, 93.0]
    obecna_cena = 91.0
    
    dd = oblicz_drawdown(obecna_cena, testowa_historia_cen)
    print(f"Wyliczony Drawdown od szczytu (102.0 -> 91.0): {dd}% (Oczekiwane: ~10.78%)")
    
    # Symulujemy 15 dni stałego trendu spadkowego, aby przetestować RSI
    ceny_rsi_test = [100.0, 98.0, 96.0, 95.0, 93.0, 91.0, 89.0, 88.0, 85.0, 84.0, 82.0, 80.0, 79.0, 75.0, 70.0]
    rsi = oblicz_rsi(ceny_rsi_test)
    print(f"Wyliczone RSI dla trendu spadkowego: {rsi} (Oczekiwane niskie RSI, < 30)")