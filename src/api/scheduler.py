from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy.future import select
from datetime import datetime, timezone
import logging

from src.core.database import async_session
from src.models.ticker import Ticker
from src.models.price import PriceHistory
from src.models.alert import AlertHistory
from src.services.market_data import pobierz_najnowsza_cene
from src.services.indicators import oblicz_drawdown, oblicz_rsi
from src.services.notifier import wyslij_alert_discord

# Ustawiamy podstawowy logger, żebyśmy widzieli w konsoli co robi scheduler
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("Scheduler")

async def uruchom_pipeline_monitorowania():
    logger.info("--- ROZPOCZYNAM CYKL SKANOWANIA GIEŁDY ---")
    
    async with async_session() as session:
        # 1. Pobieramy tylko aktywne tickery z bazy danych
        query = select(Ticker).where(Ticker.is_active == True)
        result = await session.execute(query)
        tickers = result.scalars().all()
        
        if not tickers:
            logger.info("Brak aktywnych spółek do monitorowania.")
            return

        for ticker in tickers:
            try:
                logger.info(f"Przetwarzam: {ticker.symbol}")
                
                # 2. Pobieramy najnowsze dane z Yahoo Finance
                dane_live = pobierz_najnowsza_cene(ticker.symbol)
                
                # 3. Pobieramy historię cen z bazy dla tego tickera (potrzebne do RSI i Drawdown)
                # Wyciągamy ostatnie 30 wpisów
                query_history = (
                    select(PriceHistory.price)
                    .where(PriceHistory.ticker_id == ticker.id)
                    .order_by(PriceHistory.timestamp.desc())
                    .limit(30)
                )
                res_history = await session.execute(query_history)
                historia_cen = res_history.scalars().all()
                
                # Odwracamy historię, żeby była chronologicznie od najstarszej do najnowszej
                historia_cen = list(reversed(historia_cen))
                
                # 4. Obliczamy wskaźniki matematyczne
                # Przekazujemy aktualną cenę i historię
                dd_val = oblicz_drawdown(dane_live["cena"], historia_cen)
                rsi_val = oblicz_rsi(historia_cen + [dane_live["cena"]]) # Doklejamy aktualną cenę do rsi
                
                # 5. Zapisujemy nowy punkt cenowy do bazy danych
                nowa_cena = PriceHistory(
                    ticker_id=ticker.id,
                    timestamp=datetime.now(timezone.utc),
                    price=dane_live["cena"],
                    volume=dane_live["wolumen"],
                    rsi_value=rsi_val
                )
                session.add(nowa_cena)
                
                # 6. Sprawdzamy warunki alertów (np. Drawdown)
                if dd_val >= ticker.alert_drawdown:
                    logger.warning(f"🚨 WYKRYTO DRAWDOWN na {ticker.symbol}: {dd_val}%")
                    
                    # Sprawdzamy, czy nie wysłaliśmy takiego samego alertu w ciągu ostatnich 15 minut (Deduplikacja)
                    msg = f"Cena {ticker.name} ({ticker.symbol}) zaliczyła spadek o {dd_val}% od lokalnego szczytu!"
                    
                    # Wysyłamy powiadomienie
                    alert_wyslany = await wyslij_alert_discord(
                        symbol=ticker.symbol,
                        typ_alertu="DRAWDOWN",
                        aktualna_cena=dane_live["cena"],
                        wartosc_wskaznika=dd_val,
                        wiadomosc=msg
                    )
                    
                    if alert_wyslany:
                        # Zapisujemy fakt wysłania alertu do bazy logów
                        nowy_log_alertu = AlertHistory(
                            ticker_id=ticker.id,
                            alert_type="DRAWDOWN",
                            price_at_alert=dane_live["cena"],
                            message=msg
                        )
                        session.add(nowy_log_alertu)

                # Sprawdzamy warunek RSI (wyprzedanie rynku)
                if rsi_val is not None and rsi_val <= ticker.alert_rsi:
                    logger.warning(f"🚨 WYKRYTO NISKIE RSI na {ticker.symbol}: {rsi_val}")
                    msg_rsi = f"Wskaźnik RSI dla {ticker.name} wynosi {rsi_val}. Spółka jest skrajnie wyprzedana!"
                    
                    alert_wyslany = await wyslij_alert_discord(
                        symbol=ticker.symbol,
                        typ_alertu="RSI",
                        aktualna_cena=dane_live["cena"],
                        wartosc_wskaznika=rsi_val,
                        wiadomosc=msg_rsi
                    )
                    
                    if alert_wyslany:
                        nowy_log_alertu = AlertHistory(
                            ticker_id=ticker.id,
                            alert_type="RSI",
                            price_at_alert=dane_live["cena"],
                            message=msg_rsi
                        )
                        session.add(nowy_log_alertu)
                        
            except Exception as e:
                logger.error(f"Błąd przetwarzania tickera {ticker.symbol}: {e}")
                
        # Zatwierdzamy wszystkie operacje w bazie danych dla tego cyklu
        await session.commit()
        logger.info("--- KONIEC CYKLU SKANOWANIA ---")

# Inicjalizacja harmonogramu zadań
scheduler = AsyncIOScheduler()

def wystartuj_scheduler():
    # Dodajemy zadanie do odpalania co 5 minut (do testów możesz zmienić na minutes=1 lub seconds=30)
    scheduler.add_job(uruchom_pipeline_monitorowania, "interval", minutes=5)
    scheduler.start()
    logger.info("APScheduler został uruchomiony i odlicza czas do skanowania.")