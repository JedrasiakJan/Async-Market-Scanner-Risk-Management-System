from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy.future import select
from sqlalchemy import update, delete
from datetime import datetime, timezone, timedelta
import logging
import pandas as pd
import yfinance as yf

from src.core.database import async_session
from src.models.ticker import Ticker
from src.models.price import PriceHistory
from src.models.alert import AlertHistory
from src.services.market_data import pobierz_serie_intraday
from src.services.indicators import oblicz_wskazniki_techniczne
from src.services.notifier import wyslij_alert_discord
from src.models.portfolio import VirtualPosition

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("Scheduler")

async def uruchom_pipeline_monitorowania():
    logger.info("--- ROZPOCZYNAM CYKL STRATEGII CONFLUENCE & ZARZĄDZANIA TP/SL (15m) ---")
    
    async with async_session() as session:
        # =========================================================================
        # ZADANIE 1: MONITOROWANIE I ROZLICZANIE OTWARTYCH POZYCJI (TAKE PROFIT / STOP LOSS)
        # =========================================================================
        query_open_positions = select(VirtualPosition, Ticker).join(Ticker).where(VirtualPosition.status == "OPEN")
        res_open = await session.execute(query_open_positions)
        otwarte_pozycje = res_open.all()  # Zwraca krotki (VirtualPosition, Ticker)

        # Słownik podręczny na ceny pobrane z Yahoo, by nie odpytywać API dwa razy o tę samą spółkę
        pobrane_ceny_live = {}

        if otwarte_pozycje:
            logger.info(f"💼 Wykryto {len(otwarte_pozycje)} otwartych pozycji. Sprawdzam warunki wyjścia TP/SL...")
            
            for pozycja, ticker in otwarte_pozycje:
                try:
                    logger.info(f"Śledzę otwartą pozycję dla: {ticker.symbol}")
                    
                    # Pobieramy najświeższe dane dla spółki, którą aktualnie posiadamy w portfelu
                    df_intraday = pobierz_serie_intraday(ticker.symbol)
                    if df_intraday.empty:
                        continue
                    
                    cena_live = float(df_intraday.iloc[-1]["Close"])
                    pobrane_ceny_live[ticker.symbol] = df_intraday # Zapisujemy DF, wykorzystamy go potem w Zadaniu 2
                    
                    # Obliczamy matematykę wyniku procentowego
                    wynik_procentowy = ((cena_live - pozycja.buy_price) / pozycja.buy_price) * 100
                    
                    PROG_TAKE_PROFIT = 5.0   # +5%
                    PROG_STOP_LOSS = -3.0    # -3%
                    
                    czy_zamykamy = False
                    powod_wyjscia = ""
                    
                    if wynik_procentowy >= PROG_TAKE_PROFIT:
                        czy_zamykamy = True
                        powod_wyjscia = "TAKE PROFIT (Zysk 📈)"
                    elif wynik_procentowy <= PROG_STOP_LOSS:
                        czy_zamykamy = True
                        powod_wyjscia = "STOP LOSS (Ochrona kapitału 📉)"
                        
                    if czy_zamykamy:
                        wartosc_koncowa = pozycja.quantity * cena_live
                        zrealizowany_zysk_strata = wartosc_koncowa - pozycja.invested_capital
                        teraz_utc = datetime.now(timezone.utc)
                        
                        # Aktualizujemy obiekt w pamięci SQLAlchemy (Unit of Work automatycznie wykryje zmianę i wyśle UPDATE)
                        pozycja.status = "CLOSED"
                        pozycja.sell_price = cena_live
                        pozycja.sell_timestamp = teraz_utc
                        pozycja.realized_pnl = zrealizowany_zysk_strata
                        
                        msg_zamkniecia = (
                            f"💰 **[PORTFEL] Transakcja ZAMKNIĘTA automatycznie dla {ticker.symbol}**!\n"
                            f"• **Powód**: {powod_wyjscia}\n"
                            f"• **Cena zakupu**: ${pozycja.buy_price:.2f} -> **Cena sprzedaży**: ${cena_live:.2f}\n"
                            f"• **Wynik procentowy**: {wynik_procentowy:+.2f}%\n"
                            f"• **Zrealizowany zysk/strata**: {zrealizowany_zysk_strata:+.2f}$"
                        )
                        logger.warning(msg_zamkniecia)
                        
                        # Wyślij powiadomienie na Discorda
                        await wyslij_alert_discord(
                            symbol=ticker.symbol,
                            typ_alertu="STRATEGY_SELL",
                            aktualna_cena=cena_live,
                            wartosc_wskaznika=wynik_procentowy,
                            wiadomosc=msg_zamkniecia
                        )
                        
                except Exception as ex_pos:
                    logger.error(f"Błąd rozliczania pozycji dla {ticker.symbol}: {ex_pos}")
        else:
            logger.info("💼 Brak otwartych pozycji do weryfikacji progów TP/SL.")

        # =========================================================================
        # ZADANIE 2: STANDARDOWY PIPELINE MONITOROWANIA I SZUKANIA SYGNAŁÓW
        # =========================================================================
        query = select(Ticker).where(Ticker.is_active == True)
        result = await session.execute(query)
        tickers = result.scalars().all()
        
        if not tickers:
            logger.info("Brak aktywnych spółek do monitorowania.")
            return

        for ticker in tickers:
            try:
                # Zapobiegamy otwieraniu ponownych pozycji na tej samej spółce, jeśli jedna już jest otwarta!
                query_check_open = select(VirtualPosition).where(
                    VirtualPosition.ticker_id == ticker.id, 
                    VirtualPosition.status == "OPEN"
                )
                res_check_open = await session.execute(query_check_open)
                istniejaca_pozycja = res_check_open.scalars().first()
                
                if istniejaca_pozycja:
                    logger.info(f"⚖️ {ticker.symbol}: Posiadasz już otwartą pozycję w portfelu. Pomijam generowanie nowych sygnałów zakupu.")
                    continue

                logger.info(f"Analizuję technicznie: {ticker.symbol}")
                
                # Pobieramy serię danych (bierzemy z pamięci podręcznej, jeśli pobraliśmy ją w Zadaniu 1)
                df_intraday = pobrane_ceny_live.get(ticker.symbol)
                if df_intraday is None:
                    df_intraday = pobierz_serie_intraday(ticker.symbol)
                
                if df_intraday.empty:
                    logger.warning(f"Brak danych giełdowych dla symbolu: {ticker.symbol}")
                    continue
                
                df_analizowany = oblicz_wskazniki_techniczne(df_intraday)
                
                # --- SYNCHRONIZACJA DANYCH Z BAZĄ ---
                existing_ts_query = select(PriceHistory.timestamp).where(PriceHistory.ticker_id == ticker.id)
                existing_res = await session.execute(existing_ts_query)
                zapisane_daty = set(existing_res.scalars().all())

                punkty_do_dodania = []
                
                for indeks_czasu, rekord in df_analizowany.iterrows():
                    assert isinstance(indeks_czasu, pd.Timestamp)
                    czas_punktu = indeks_czasu.to_pydatetime()
                    if czas_punktu.tzinfo is None:
                        czas_punktu = czas_punktu.replace(tzinfo=timezone.utc)
                    else:
                        czas_punktu = czas_punktu.astimezone(timezone.utc)
                    
                    if czas_punktu in zapisane_daty:
                        continue
                        
                    nowy_wpis = PriceHistory(
                        ticker_id=ticker.id,
                        timestamp=czas_punktu,
                        price=float(rekord["Close"]),
                        volume=int(rekord["Volume"]),
                        rsi_value=float(rekord["rsi"]) if not pd.isna(rekord["rsi"]) else None,
                        ema_50=float(rekord["ema_50"]) if not pd.isna(rekord["ema_50"]) else None,
                        ema_200=float(rekord["ema_200"]) if not pd.isna(rekord["ema_200"]) else None,
                        bb_upper=float(rekord["bb_upper"]) if not pd.isna(rekord["bb_upper"]) else None,
                        bb_lower=float(rekord["bb_lower"]) if not pd.isna(rekord["bb_lower"]) else None,
                        macd_line=float(rekord["macd_line"]) if not pd.isna(rekord["macd_line"]) else None,
                        macd_signal=float(rekord["macd_signal"]) if not pd.isna(rekord["macd_signal"]) else None
                    )
                    punkty_do_dodania.append(nowy_wpis)
                
                if punkty_do_dodania:
                    session.add_all(punkty_do_dodania)
                    logger.info(f"📊 Zasilono bazę o {len(punkty_do_dodania)} nowych historycznych punktów dla {ticker.symbol}.")
                else:
                    logger.info(f"✅ Historia dla {ticker.symbol} jest aktualna.")

                # WYCIĄGAMY NAJŚWIEŻSZY PUNKT DO STRATEGII DECYZYJNEH
                ostatni_rekord = df_analizowany.iloc[-1]
                
                cena_live = float(ostatni_rekord["Close"])
                rsi_live = float(ostatni_rekord["rsi"]) if not pd.isna(ostatni_rekord["rsi"]) else None
                ema_200_live = float(ostatni_rekord["ema_200"]) if not pd.isna(ostatni_rekord["ema_200"]) else None
                bb_lower_live = float(ostatni_rekord["bb_lower"]) if not pd.isna(ostatni_rekord["bb_lower"]) else None
                
                # SPRAWDZENIE ZBIEGU SYGNAŁÓW (CONFLUENCE STRATEGY)
                if rsi_live is not None and ema_200_live is not None and bb_lower_live is not None:
                    
                    czy_trend_wzrostowy = cena_live > ema_200_live
                    czy_rsi_wyprzedane = rsi_live <= ticker.alert_rsi
                    czy_bollinger_przebity = cena_live <= bb_lower_live

                    if czy_trend_wzrostowy and czy_rsi_wyprzedane and czy_bollinger_przebity:
                        
                        # ANTY-SPAM 4H
                        prog_czasowy = datetime.now(timezone.utc) - timedelta(hours=4)
                        query_check_alert = (
                            select(AlertHistory)
                            .where(AlertHistory.ticker_id == ticker.id)
                            .where(AlertHistory.alert_type == "STRATEGY_BUY")
                            .where(AlertHistory.timestamp >= prog_czasowy)
                        )
                        res_alert = await session.execute(query_check_alert)
                        ostatni_podobny_alert = res_alert.scalars().first()
                        
                        if ostatni_podobny_alert:
                            logger.info(f"⏳ {ticker.symbol} generuje sygnał, ale powiadomienie zostało wyciszone (blokada anty-spam 4h).")
                            continue
                        
                        # MODUŁ WYSYŁKI DISCORD
                        logger.warning(f"⚡⚡ ZBIEG SYGNAŁÓW (CONFLUENCE) na {ticker.symbol}! Generuję alert.")
                        
                        msg_confluence = (
                            f"📈 **Sygnał Zakupu (Confluence 15m) dla {ticker.symbol}**!\n"
                            f"• **Cena** ({cena_live:.2f}) utrzymała się w trendzie nad EMA 200 ({ema_200_live:.2f}).\n"
                            f"• **Wstęgi Bollingera**: Cena naruszyła dolne ograniczenie ({bb_lower_live:.2f}).\n"
                            f"• **Wskaźnik RSI**: Wynosi {rsi_live:.2f} (Sygnał technicznego wyprzedania)."
                        )
                        
                        alert_wyslany = await wyslij_alert_discord(
                            symbol=ticker.symbol,
                            typ_alertu="STRATEGY_BUY",
                            aktualna_cena=cena_live,
                            wartosc_wskaznika=rsi_live,
                            wiadomosc=msg_confluence
                        )
                        
                        if alert_wyslany:
                            nowy_log_alertu = AlertHistory(
                                ticker_id=ticker.id,
                                alert_type="STRATEGY_BUY",
                                price_at_alert=cena_live,
                                message=msg_confluence
                            )
                            session.add(nowy_log_alertu)
                            
                            # AUTOMATYCZNE OTWARCIE POZYCJI W PORTFELU
                            kwota_na_wejscie = 10000.0
                            sztuk = kwota_na_wejscie / cena_live
                            
                            nowa_pozycja = VirtualPosition(
                                ticker_id=ticker.id,
                                status="OPEN",
                                buy_timestamp=datetime.now(timezone.utc),
                                buy_price=cena_live,
                                quantity=sztuk,
                                invested_capital=kwota_na_wejscie
                            )
                            session.add(nowa_pozycja)
                            logger.info(f"💼 [Portfolio] Automatycznie otwarto pozycję LONG dla {ticker.symbol}. Kupiono {sztuk:.4f} sztuk.")
                    else:
                        logger.info(f"⚖️ {ticker.symbol}: Filtry strategii niespełnione. Bot czeka na lepszą okazję.")
                            
            except Exception as e:
                logger.error(f"Błąd przetwarzania strategii dla {ticker.symbol}: {e}")
                
        # --- AUTOMATYCZNY ODKURZACZ BAZY (RETENCJA DANYCH) ---
        try:
            granica_retencji = datetime.now(timezone.utc) - timedelta(days=30)
            stmt_clean = delete(PriceHistory).where(PriceHistory.timestamp < granica_retencji)
            result_clean = await session.execute(stmt_clean)
            liczba_usunietych = getattr(result_clean, "rowcount", 0)
            if liczba_usunietych > 0:
                logger.info(f"🧹 Data Retention: Usunięto {liczba_usunietych} przestarzałych punktów cenowych.")
        except Exception as e_clean:
            logger.error(f"Błąd podczas czyszczenia bazy: {e_clean}")
            
        await session.commit()
        logger.info("--- KONIEC CYKLU STRATEGII ---")

scheduler = AsyncIOScheduler()

def wystartuj_scheduler():
    scheduler.add_job(uruchom_pipeline_monitorowania, "interval", minutes=15)
    scheduler.start()
    logger.info("APScheduler został uruchomiony w trybie Intraday Strategy z obsługą TP/SL (15m).")