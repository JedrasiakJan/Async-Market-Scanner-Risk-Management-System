from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import String, Boolean, Float, Integer
from src.core.database import Base
from typing import List, TYPE_CHECKING

# Te importy zostaną wykonane TYLKO przez linter/edytor w celu weryfikacji typów
if TYPE_CHECKING:
    from src.models.price import PriceHistory
    from src.models.alert import AlertHistory

class Ticker(Base):
    __tablename__ = "tickers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(10), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    
    alert_drawdown: Mapped[float] = mapped_column(Float, default=5.0)
    alert_rsi: Mapped[int] = mapped_column(Integer, default=30)

    prices: Mapped[List["PriceHistory"]] = relationship("PriceHistory", back_populates="ticker", cascade="all, delete-orphan")
    alerts: Mapped[List["AlertHistory"]] = relationship("AlertHistory", back_populates="ticker", cascade="all, delete-orphan")