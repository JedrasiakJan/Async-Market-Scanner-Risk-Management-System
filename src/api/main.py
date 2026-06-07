from fastapi import FastAPI
from contextlib import asynccontextmanager
from sqlalchemy.future import select

from src.core.database import engine, Base, async_session
from src.models.ticker import Ticker
from src.api.scheduler import wystartuj_scheduler, scheduler, uruchom_pipeline_monitorowania

@asynccontextmanager
async def lifespan(app: FastAPI):
    # === SEKCJA STARTOWA (Gdy serwer wstaje) ===
    print("[FastAPI] Inicjalizacja struktur systemowych...")
    async with engine.begin() as conn:
        # Linia drop_all zostaje zakomentowana, aby nie kasować zebranych danych przy restarcie:
        # await conn.run_sync(Base.metadata.drop_all)
        
        # Tworzymy tabele, jeśli jeszcze nie istnieją w pliku .db
        await conn.run_sync(Base.metadata.create_all)
        
    # Dodajemy domyślne spółki do testów, jeśli baza jest pusta
    async with async_session() as session:
        result = await session.execute(select(Ticker))
        if not result.scalars().first():
            print("[FastAPI] Baza pusta. Dodaję domyślne spółki do monitorowania...")
            default_tickers = [
                Ticker(symbol="AAPL", name="Apple Inc.", alert_drawdown=2.0, alert_rsi=35),
                Ticker(symbol="TSLA", name="Tesla Inc.", alert_drawdown=5.0, alert_rsi=30),
                Ticker(symbol="GOOGL", name="Alphabet Inc. (Google)", alert_drawdown=2.5, alert_rsi=35),
                Ticker(symbol="CS.PA", name="AXA SA", alert_drawdown=3.0, alert_rsi=30),
                Ticker(symbol="BNP.PA", name="BNP Paribas", alert_drawdown=4.0, alert_rsi=30)
            ]
            session.add_all(default_tickers)
            await session.commit()
            
    # Uruchamiamy automatyczny scheduler w tle
    wystartuj_scheduler()
    
    # Odpalamy jeden cykl skanowania OD RAZU przy starcie, żeby zweryfikować połączenie
    await uruchom_pipeline_monitorowania()
    
    yield
    # === SEKCJA KOŃCOWA (Gdy wyłączamy serwer) ===
    print("[FastAPI] Zamykanie schedulera...")
    scheduler.shutdown()

# Inicjalizacja aplikacji FastAPI wraz z konfiguracją cyklu życia (lifespan)
app = FastAPI(title="Financial Alert Bot Backend", lifespan=lifespan)

@app.get("/")
def read_root():
    return {"status": "running", "message": "Backend bota finansowego działa bez zarzutu."}