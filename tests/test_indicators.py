import pytest
import pandas as pd
import numpy as np
from src.services.indicators import oblicz_wskazniki_techniczne, oblicz_drawdown

def test_oblicz_drawdown():
    """Testuje czy funkcja prawidłowo wylicza procentowe obsunięcie ceny."""
    historia = [100.0, 105.0, 110.0, 108.0]
    aktualna_cena = 99.0
    
    # Maksimum w historii to 110.0. Spadek z 110 do 99 to dokładnie 10%
    wynik = oblicz_drawdown(aktualna_cena, historia)
    assert wynik == 10.0

def test_oblicz_wskazniki_techniczne_generuje_kolumny():
    """Sprawdza, czy funkcja prawidłowo dokleja nowe kolumny matematyczne do DataFrame."""
    # Tworzymy sztuczne dane (250 wierszy, żeby EMA 200 miało z czego się policzyć)
    baza_cen = np.linspace(100, 150, 250)
    sztuczne_dane = pd.DataFrame({
        'Close': baza_cen,
        'Volume': [1000] * 250
    })
    
    df_wynik = oblicz_wskazniki_techniczne(sztuczne_dane)
    
    # Weryfikujemy czy kolumny fizycznie istnieją w obiekcie po kalkulacji
    assert 'ema_50' in df_wynik.columns
    assert 'ema_200' in df_wynik.columns
    assert 'rsi' in df_wynik.columns
    assert 'bb_upper' in df_wynik.columns
    assert 'bb_lower' in df_wynik.columns
    
    # Sprawdzamy czy ostatni wiersz nie jest pusty (None/NaN)
    assert not pd.isna(df_wynik['ema_200'].iloc[-1])

def test_sygnal_confluence_warunki():
    """
    Symuluje optymalny spadek ceny w silnym trendzie wzrostowym,
    sprawdzając czy silnik wygeneruje zbieg sygnałów technicznych.
    """
    # Tworzymy stabilny, silny trend wzrostowy od 150 do 300 dolarów
    ceny = list(np.linspace(150, 300, 240))
    
    # Symulujemy dynamiczną, rynkową korektę na ostatniej świeczce (spadek z 300 na 245)
    # Przy takim układzie cena spadnie poniżej dolnej wstęgi BB, RSI tąpnie,
    # ale utrzyma się nad rosnącą linią EMA 200 (która będzie w okolicach 230-240)
    ceny[-1] = 245.0
    
    sztuczne_dane = pd.DataFrame({
        'Close': ceny,
        'Volume': [5000] * 240
    })
    
    df_wynik = oblicz_wskazniki_techniczne(sztuczne_dane)
    ostatni_rekord = df_wynik.iloc[-1]
    
    cena_nad_ema200 = ostatni_rekord['Close'] > ostatni_rekord['ema_200']
    rsi_wyprzedane = ostatni_rekord['rsi'] <= 35
    bollinger_przebity = ostatni_rekord['Close'] <= ostatni_rekord['bb_lower']
    
    # Logowanie pomocnicze
    print(f"\n[TEST LOG] Cena: {ostatni_rekord['Close']}, EMA200: {ostatni_rekord['ema_200']:.2f}, RSI: {ostatni_rekord['rsi']:.2f}, BB_Lower: {ostatni_rekord['bb_lower']:.2f}")
    
    # Sprawdzamy czy zbieg sygnałów (Confluence) został poprawnie zidentyfikowany
    assert cena_nad_ema200, "Cena powinna być nad EMA 200 (trend wzrostowy)"
    assert rsi_wyprzedane, "RSI powinno wskazywać wyprzedanie (<= 35)"
    assert bollinger_przebity, "Cena powinna przebić dolną wstęgę Bollingera"