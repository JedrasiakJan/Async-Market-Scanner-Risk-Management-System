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
    conn = sqlite3.connect("financial_bot.db")
    
    # Pobieramy pełną konfigurację tickerów
    tickers_df = pd.read_sql_query("SELECT * FROM tickers", conn)
    
    # Pobieramy historię cen z limitem i formatowaniem czasu bezpośrednio w SQL
    query_prices = """
        SELECT 
            ph.id, ph.ticker_id, ph.price, ph.volume, ph.rsi_value, 
            ph.ema_50, ph.ema_200, ph.bb_upper, ph.bb_lower, ph.macd_line, ph.macd_signal,
            strftime('%m-%d %H:%M', ph.timestamp) as timestamp,
            t.symbol 
        FROM price_history ph
        JOIN tickers t ON ph.ticker_id = t.id
        ORDER BY ph.timestamp DESC
        LIMIT 4000
    """
    prices_df = pd.read_sql_query(query_prices, conn)
    
    # Pobieramy historię alertów
    query_alerts = """
        SELECT ah.*, t.symbol 
        FROM alert_history ah
        JOIN tickers t ON ah.ticker_id = t.id
        ORDER BY ah.timestamp DESC
    """
    alerts_df = pd.read_sql_query(query_alerts, conn)
    
    # NOWOŚĆ: Pobieramy otwarte pozycje z wirtualnego portfela
    try:
        query_portfolio = """
            SELECT vp.*, t.symbol 
            FROM virtual_portfolio vp
            JOIN tickers t ON vp.ticker_id = t.id
            WHERE vp.status = 'OPEN'
            ORDER BY vp.buy_timestamp DESC
        """
        portfolio_df = pd.read_sql_query(query_portfolio, conn)
    except Exception:
        # Jeśli tabela jeszcze nie powstała w bazie, zwracamy pusty DataFrame
        portfolio_df = pd.DataFrame()
    
    conn.close()
    return tickers_df, prices_df, alerts_df, portfolio_df

# 3. Projektowanie interfejsu (UI)
st.title("📈 Financial Alert Bot – Panel Kontrolny")
st.markdown("Monitorowanie wskaźników giełdowych na żywo oraz status operacyjny systemu w strategii Intraday (Confluence).")
st.divider()

try:
    # Ładujemy komplet danych z bazy
    tickers, prices, alerts, portfolio = pobierz_dane_z_bazy()

    # --- SEKCJA METRYK GŁÓWNYCH ---
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric(label="Monitorowane Spółki", value=len(tickers))
    with col2:
        st.metric(label="Zapisane punkty cenowe (Łącznie)", value=len(prices))
    with col3:
        st.metric(label="Wysłane alerty na Discorda", value=len(alerts))

    st.divider()

    # --- SEKCJA ZAKŁADEK (DODANO CZWARTĄ ZAKŁADKĘ NA PORTFEL) ---
    tab1, tab2, tab3, tab4 = st.tabs([
        "📊 Dane Live & Wykresy", 
        "⚙️ Zarządzanie Spółkami", 
        "🚨 Logi Alertów",
        "💼 Wirtualny Portfel"
    ])

    with tab1:
        st.subheader("Ostatnie notowania i wskaźniki techniczne (Live)")
        if not prices.empty:
            ostatnie_ceny = prices.groupby('symbol').first().reset_index()
            
            st.dataframe(
                ostatnie_ceny[[
                    'symbol', 'price', 'rsi_value', 'ema_50', 'ema_200', 
                    'bb_upper', 'bb_lower', 'macd_line', 'macd_signal', 'timestamp'
                ]].round(2), 
                width="stretch",
                hide_index=True
            )
            
            st.divider()
            
            st.subheader("Analityka szczegółowa spółki")
            wybrany_symbol = st.selectbox("Wybierz spółkę do analizy technicznej:", tickers['symbol'].unique())
            
            # Filtrujemy serię do wykresu (ostatnie 150 punktów chronologicznie)
            dane_wybranej_spolki = prices[prices['symbol'] == wybrany_symbol].head(150).sort_values('timestamp', ascending=True)
            
            if not dane_wybranej_spolki.empty:
                wykres_col, metryki_col = st.columns([3, 1])
                
                with wykres_col:
                    st.markdown("### 📈 Wykres Cenowy & Kanał Zmienności")
                    chart_cena = dane_wybranej_spolki.set_index('timestamp')[['price', 'ema_50', 'ema_200', 'bb_upper', 'bb_lower']]
                    st.line_chart(chart_cena, width="stretch")
                    
                    st.markdown("### 📊 Oscylator Pędu RSI (Sygnał Wyprzedania)")
                    rsi_data = dane_wybranej_spolki.set_index('timestamp')[['rsi_value']].copy()
                    rsi_data['Prog_Zakupu (35)'] = 35.0
                    
                    st.line_chart(rsi_data, width="stretch", color=["#FF4B4B", "#00FF00"])
                    st.caption("💡 STRATEGIA: Kiedy zielona linia RSI spada PONIŻEJ czerwonej linii (35), a na górnym wykresie cena dotyka dolnej wstęgi (bb_lower) -> Mamy zbieg sygnałów do zakupu!")
                
                with metryki_col:
                    st.markdown("**Aktualne wskaźniki pędu**")
                    ostatni_wpis = dane_wybranej_spolki.iloc[-1]
                    
                    st.metric(label="Cena Live", value=f"${ostatni_wpis['price']:.2f}")
                    st.metric(label="RSI (14)", value=f"{ostatni_wpis['rsi_value']:.2f}")
                    st.metric(label="MACD Line", value=f"{ostatni_wpis['macd_line']:.2f}")
                    st.metric(label="MACD Signal", value=f"{ostatni_wpis['macd_signal']:.2f}")
                    
                    odleglosc_do_bb = ostatni_wpis['price'] - ostatni_wpis['bb_lower']
                    if odleglosc_do_bb <= 0:
                        st.error("⚠️ Cena przebiła Bollinger Lower!")
                    else:
                        st.success(f"Nad wsparciem BB: +${odleglosc_do_bb:.2f}")
        else:
            st.info("Baza danych jest jeszcze pusta. Poczekaj chwilę na pierwszy cykl skanowania.")

    with tab2:
        st.subheader("⚙️ Zarządzanie monitorowanymi spółkami")
        
        with st.expander("➕ Dodaj nową spółkę do systemu", expanded=False):
            with st.form("form_dodaj_ticker", clear_on_submit=True):
                col_sym, col_nam = st.columns(2)
                with col_sym:
                    nowy_symbol = st.text_input("Symbol giełdowy (np. NVDA, MSFT, BTC-USD):").strip().upper()
                with col_nam:
                    nowy_name = st.text_input("Nazwa firmy / opis (np. NVIDIA Corporation):").strip()
                
                col_rsi, col_dd = st.columns(2)
                with col_rsi:
                    nowy_rsi = st.slider("Próg alarmowy RSI (Confluence)", min_value=10, max_value=50, value=35, step=1)
                with col_dd:
                    nowy_drawdown = st.slider("Próg spadku ceny od szczytu (%)", min_value=1.0, max_value=20.0, value=3.0, step=0.5)
                
                submit_button = st.form_submit_button("Dodaj spółkę do bazy")
                
                if submit_button:
                    if not nowy_symbol:
                        st.error("Musisz podać symbol spółki!")
                    else:
                        try:
                            conn = sqlite3.connect("financial_bot.db")
                            cursor = conn.cursor()
                            cursor.execute("SELECT id FROM tickers WHERE symbol = ?", (nowy_symbol,))
                            if cursor.fetchone():
                                st.warning(f"Spółka {nowy_symbol} jest już dodana do systemu!")
                            else:
                                cursor.execute("""
                                    INSERT INTO tickers (symbol, name, alert_drawdown, alert_rsi, is_active)
                                    VALUES (?, ?, ?, ?, 1)
                                """, (nowy_symbol, nowy_name if nowy_name else nowy_symbol, nowy_drawdown, nowy_rsi))
                                conn.commit()
                                st.success(f"🔥 Pomyślnie dodano {nowy_symbol} do bazy!")
                            conn.close()
                            st.rerun()
                        except Exception as ex:
                            st.error(f"Błąd zapisania do bazy: {ex}")

        st.divider()
        st.markdown("**Aktualnie śledzone instrumenty w bazie danych oraz ich progi:**")
        
        st.dataframe(
            tickers[['id', 'symbol', 'name', 'alert_drawdown', 'alert_rsi', 'is_active']], 
            width="stretch",
            hide_index=True
        )
        st.caption("Możesz aktywować nowe spółki wpisując ich oficjalne symbole z Yahoo Finance.")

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

    with tab4:
        st.subheader("💼 Stan Twojego Wirtualnego Portfela (Paper Trading)")
        st.markdown("Pozycje otwierane i śledzone automatycznie przez algorytm bota w oparciu o budżet $10,000 na transakcję.")
        
        if not portfolio.empty:
            portfolio_rows = []
            globalny_pnl = 0.0
            
            for _, pos in portfolio.iterrows():
                # Szukamy najświeższej ceny rynkowej dla tej konkretnej spółki
                akt_cena_df = prices[prices['symbol'] == pos['symbol']]
                if not akt_cena_df.empty:
                    cena_rynkowa = float(akt_cena_df.iloc[0]['price'])
                else:
                    cena_rynkowa = float(pos['buy_price'])
                
                # Obliczenia pozycji
                biezaca_wartosc = pos['quantity'] * cena_rynkowa
                pnl_dolar = biezaca_wartosc - pos['invested_capital']
                pnl_procent = (pnl_dolar / pos['invested_capital']) * 100
                globalny_pnl += pnl_dolar
                
                portfolio_rows.append({
                    "Spółka": pos['symbol'],
                    "Cena wejścia": f"${pos['buy_price']:.2f}",
                    "Aktualna cena": f"${cena_rynkowa:.2f}",
                    "Ilość akcji": round(pos['quantity'], 2),
                    "Zainwestowano": f"${pos['invested_capital']:.2f}",
                    "Wartość pozycji": f"${biezaca_wartosc:.2f}",
                    "Zysk/Strata ($)": f"${pnl_dolar:.2f}",
                    "Zysk/Strata (%)": f"{pnl_procent:.2f}%"
                })
                
            # Wyświetlamy podsumowanie finansowe portfela
            if globalny_pnl >= 0:
                st.success(f"### Łączny wynik otwartych pozycji: +${globalny_pnl:.2f} 📈")
            else:
                st.error(f"### Łączny wynik otwartych pozycji: -${abs(globalny_pnl):.2f} 📉")
                
            st.dataframe(pd.DataFrame(portfolio_rows), width="stretch", hide_index=True)
        else:
            st.info("Brak otwartych pozycji w portfelu. System czeka na wystąpienie pierwszego sygnału Confluence.")
    with tab4:
        st.subheader("💼 Stan Twojego Wirtualnego Portfela (Paper Trading)")
        st.markdown("Pozycje zarządzane automatycznie przez algorytm bota (Take Profit: +5%, Stop Loss: -3%).")
        
        # Pobieramy z bazy na świeżo dane o zamkniętych pozycjach do statystyk
        conn = sqlite3.connect("financial_bot.db")
        try:
            zamkniete_df = pd.read_sql_query("""
                SELECT vp.*, t.symbol 
                FROM virtual_portfolio vp
                JOIN tickers t ON vp.ticker_id = t.id
                WHERE vp.status = 'CLOSED'
                ORDER BY vp.sell_timestamp DESC
            """, conn)
        except Exception:
            zamkniete_df = pd.DataFrame()
        conn.close()

        # --- SEKCJA 1: OTWARTE POZYCJE ---
        st.markdown("### 🟢 Aktualnie Otwarte Pozycje")
        if not portfolio.empty:
            portfolio_rows = []
            globalny_pnl = 0.0
            
            for _, pos in portfolio.iterrows():
                akt_cena_df = prices[prices['symbol'] == pos['symbol']]
                cena_rynkowa = float(akt_cena_df.iloc[0]['price']) if not akt_cena_df.empty else float(pos['buy_price'])
                
                biezaca_wartosc = pos['quantity'] * cena_rynkowa
                pnl_dolar = biezaca_wartosc - pos['invested_capital']
                pnl_procent = (pnl_dolar / pos['invested_capital']) * 100
                globalny_pnl += pnl_dolar
                
                portfolio_rows.append({
                    "Spółka": pos['symbol'],
                    "Cena wejścia": f"${pos['buy_price']:.2f}",
                    "Aktualna cena": f"${cena_rynkowa:.2f}",
                    "Ilość akcji": round(pos['quantity'], 2),
                    "Zainwestowano": f"${pos['invested_capital']:.2f}",
                    "Wartość pozycji": f"${biezaca_wartosc:.2f}",
                    "Zysk/Strata ($)": f"${pnl_dolar:+.2f}",
                    "Zysk/Strata (%)": f"{pnl_procent:+.2f}%"
                })
                
            if globalny_pnl >= 0:
                st.success(f"##### Wynik bieżący otwartych pozycji: +${globalny_pnl:.2f} 📈")
            else:
                st.error(f"##### Wynik bieżący otwartych pozycji: -${abs(globalny_pnl):.2f} 📉")
                
            st.dataframe(pd.DataFrame(portfolio_rows), width="stretch", hide_index=True)
        else:
            st.info("Brak otwartych pozycji. System czeka na sygnały Confluence.")
            
        st.divider()

        # --- SEKCJA 2: ZAMKNIĘTE POZYCJE (HISTORIA TRADINGU) ---
        st.markdown("### 🔴 Historia Zamkniętych Transakcji (Zrealizowany Wynik)")
        if not zamkniete_df.empty:
            history_rows = []
            calkowity_zrealizowany_pnl = 0.0
            
            for _, pos in zamkniete_df.iterrows():
                zrealizowany_pnl_dolar = (pos['sell_price'] * pos['quantity']) - pos['invested_capital']
                zrealizowany_pnl_procent = (zrealizowany_pnl_dolar / pos['invested_capital']) * 100
                calkowity_zrealizowany_pnl += zrealizowany_pnl_dolar
                
                history_rows.append({
                    "Spółka": pos['symbol'],
                    "Data zakupu": pos['buy_timestamp'],
                    "Data sprzedaży": pos['sell_timestamp'],
                    "Cena zakupu": f"${pos['buy_price']:.2f}",
                    "Cena sprzedaży": f"${pos['sell_price']:.2f}",
                    "Zrealizowany PnL ($)": f"${zrealizowany_pnl_dolar:+.2f}",
                    "Zrealizowany PnL (%)": f"{zrealizowany_pnl_procent:+.2f}%"
                })
                
            if calkowity_zrealizowany_pnl >= 0:
                st.metric(label="Sumaryczny Zrealizowany Zysk (Zamknięty)", value=f"+${calkowity_zrealizowany_pnl:.2f}")
            else:
                st.metric(label="Sumaryczna Zrealizowana Strata (Zamknięta)", value=f"-${abs(calkowity_zrealizowany_pnl):.2f}")
                
            st.dataframe(pd.DataFrame(history_rows), width="stretch", hide_index=True)
        else:
            st.caption("Brak zamkniętych transakcji w historii. Żadna pozycja nie osiągnęła jeszcze progu TP (+5%) lub SL (-3%).")
except Exception as e:
    st.error(f"Problem z dostępem do bazy danych: {e}")
    st.info("Upewnij się, że serwer backendowy uvicorn został uruchomiony chociaż raz.")