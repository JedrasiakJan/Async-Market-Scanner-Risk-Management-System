from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import Integer, Float, String, DateTime, ForeignKey
from src.core.database import Base
from datetime import datetime
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from src.models.ticker import Ticker

class VirtualPosition(Base):
    __tablename__ = "virtual_portfolio"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticker_id: Mapped[int] = mapped_column(Integer, ForeignKey("tickers.id", ondelete="CASCADE"), nullable=False, index=True)
    
    status: Mapped[str] = mapped_column(String, default="OPEN", nullable=False) # OPEN / CLOSED
    buy_timestamp: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    buy_price: Mapped[float] = mapped_column(Float, nullable=False)
    quantity: Mapped[float] = mapped_column(Float, nullable=False)
    invested_capital: Mapped[float] = mapped_column(Float, nullable=False)
    
    # Dane do zamknięcia transakcji (opcjonalne na przyszłość)
    sell_timestamp: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    sell_price: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    realized_pnl: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    ticker: Mapped["Ticker"] = relationship("Ticker")