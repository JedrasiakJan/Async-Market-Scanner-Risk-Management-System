import streamlit as st
import pandas as pd
import sqlite3

# 1. Konfiguracja wyglądu strony w przeglądarce
st.set_page_config(
    page_title="Financial Alert Bot Dashboard",
    page_icon="📈",
    layout="wide"
)

# 2. Funkcja do wyciągania danych z pliku SQLite
def pobierz_dane_z_bazy():
    # Łączymy się z bazą danych, którą zarządza nasz backend
    conn = sqlite3.connect("financial_bot.db")
    
    # Pobieramy listę śledzonych firm
    tickers_df = pd.read_sql_query("SELECT * FROM tickers", conn)
    
    # Pobieramy całą historię cen połączoną z symbolem spółki (używamy SQL JOIN)
    query_prices = """
        SELECT ph.*, t.symbol 
        FROM price_history ph
        JOIN tickers t ON ph.ticker_id = t.id
        ORDER BY ph.timestamp DESC
    """
    prices_df = pd.read_sql_query(query_prices, conn)
    
    # Pobieramy historię wysłanych alertów
    query_alerts = """
        SELECT ah.*, t.symbol 
        FROM alert_history ah
        JOIN tickers t ON ah.ticker_id = t.id
        ORDER BY ah.timestamp DESC
    """
    alerts_df = pd.read_sql_query(query_alerts, conn)
    
    conn.close()
    return tickers_df, prices_df, alerts_df

# 3. Projektowanie interfejsu (UI)
st.title("📈 Financial Alert Bot – Panel Kontrolny")
st.markdown("Monitorowanie wskaźników giełdowych na żywo oraz status operacyjny systemu.")
st.divider()

try:
    # Ładujemy dane na świeżo przy każdym odświeżeniu strony
    tickers, prices, alerts = pobierz_dane_z_bazy()

    # --- SEKCJA METRYK GŁÓWNYCH (Klocki na samej górze) ---
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric(label="Monitorowane Spółki", value=len(tickers))
    with col2:
        st.metric(label="Zapisane punkty cenowe (Łącznie)", value=len(prices))
    with col3:
        st.metric(label="Wysłane alerty na Discorda", value=len(alerts))

    st.divider()

    # --- SEKCJA ZAKŁADEK ---
    tab1, tab2, tab3 = st.tabs(["📊 Dane Live & Wykresy", "⚙️ Zarządzanie Spółkami", "🚨 Logi Alertów"])

    with tab1:
        st.subheader("Ostatnie notowania w bazie")
        if not prices.empty:
            ostatnie_ceny = prices.groupby('symbol').first().reset_index()
            st.dataframe(
                ostatnie_ceny[['symbol', 'price', 'volume', 'rsi_value', 'timestamp']], 
                width="stretch",
                hide_index=True
            )
            
            st.divider()
            st.subheader("Wykres historyczny bota")
            wybrany_symbol = st.selectbox("Wybierz spółkę, aby zobaczyć historię zmian ceny:", tickers['symbol'].unique())
            
            # Filtrujemy dane i przygotowujemy czysty indeks dla wykresu
            dane_wybranej_spolki = prices[prices['symbol'] == wybrany_symbol].sort_values('timestamp')
            
            if not dane_wybranej_spolki.empty:
                # Tworzymy prostą tabelę przestawną, gdzie indeksem jest czas, a kolumną cena
                chart_data = dane_wybranej_spolki.set_index('timestamp')[['price']]
                # Przekazujemy przefiltrowany DataFrame z nowym parametrem dopasowania szerokości
                st.line_chart(chart_data, width="stretch")
        else:
            st.info("Baza danych jest jeszcze pusta. Poczekaj chwilę, aż backend pobierze pierwszy cykl danych.")

    with tab2:
        st.subheader("Aktualne progi alarmowe wczytane z bazy")
        st.dataframe(
            tickers[['id', 'symbol', 'name', 'alert_drawdown', 'alert_rsi', 'is_active']], 
            width="stretch",
            hide_index=True
        )
        st.caption("Progi możesz modyfikować bezpośrednio w bazie SQL lub w pliku main.py.")

    with tab3:
        st.subheader("Historia powiadomień wysłanych przez Webhook")
        if not alerts.empty:
            st.dataframe(
                alerts[['timestamp', 'symbol', 'alert_type', 'price_at_alert', 'message']], 
                width="stretch",
                hide_index=True
            )
        else:
            st.success("Wszystko w normie. Żaden próg alarmowy nie został jeszcze przekroczony – brak wpisów.")

except Exception as e:
    st.error(f"Problem z dostępem do bazy danych: {e}")
    st.info("Upewnij się, że serwer backendowy uvicorn został uruchomiony chociaż raz i wygenerował plik 'financial_bot.db'.")