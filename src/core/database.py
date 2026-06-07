from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import DeclarativeBase
from src.core.config import settings

# 1. Tworzymy asynchroniczny silnik bazy danych bazując na URL z pliku .env
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=False,  # Ustaw na True, jeśli chcesz widzieć surowe zapytania SQL w konsoli (przydatne do debugowania)
)

# 2. Tworzymy fabrykę sesji, która będzie generować połączenia z bazą dla naszych skryptów
async_session = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False  # Zapobiega problemom z dostępem do obiektów po zapisie do bazy
)

# 3. Klasa bazowa dla wszystkich naszych modeli (tabel) w folderze src/models/
class Base(DeclarativeBase):
    pass

# 4. Dependency (pomocnik) do wygodnego pobierania sesji bazy danych (wykorzystamy to w FastAPI i skryptach)
async def get_db():
    async with async_session() as session:
        try:
            yield session
        finally:
            await session.close()