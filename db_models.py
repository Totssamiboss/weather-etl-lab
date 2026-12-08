from datetime import datetime, date
import logging
from sqlalchemy import (
    create_engine,
    String,
    Float,
    Integer,
    Date,
    DateTime,
    UniqueConstraint,
    select,
)
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    mapped_column,
    sessionmaker,
)

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    pass


class WeatherForecast(Base):
    __tablename__ = "weather_forecast"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    forecast_date: Mapped[date] = mapped_column(Date, nullable=False)
    temp_min: Mapped[float] = mapped_column(Float, nullable=False)
    temp_max: Mapped[float] = mapped_column(Float, nullable=False)
    humidity: Mapped[int] = mapped_column(Integer, nullable=False)
    wind_speed: Mapped[float] = mapped_column(Float, nullable=False)
    description: Mapped[str] = mapped_column(String(200), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    __table_args__ = (
        UniqueConstraint("city", "forecast_date", name="uq_city_forecast_date"),
    )


class DatabaseManager:
    def __init__(self, db_url="sqlite:///weather_lab.db", user=None, password=None):
        final_url = db_url
        if user and password and "@" not in db_url and not db_url.startswith("sqlite"):
            protocol, rest = db_url.split("://", 1)
            final_url = f"{protocol}://{user}:{password}@{rest}"

        self.engine = create_engine(final_url)
        self.Session = sessionmaker(bind=self.engine)
        Base.metadata.create_all(self.engine)

    def save_forecasts(self, forecasts_data):
        added = 0
        with self.Session() as session:
            try:
                for item in forecasts_data:
                    # Не дублируем запись, если для города и даты прогноз уже сохранен
                    stmt = select(WeatherForecast).where(
                        WeatherForecast.city == item["city"],
                        WeatherForecast.forecast_date == item["forecast_date"],
                    )
                    if session.execute(stmt).scalar_one_or_none():
                        continue

                    record = WeatherForecast(
                        city=item["city"],
                        forecast_date=item["forecast_date"],
                        temp_min=item["temp_min"],
                        temp_max=item["temp_max"],
                        humidity=item["humidity"],
                        wind_speed=item["wind_speed"],
                        description=item["description"],
                    )
                    session.add(record)
                    added += 1
                session.commit()
            except SQLAlchemyError as e:
                session.rollback()
                logger.error("Ошибка записи в БД: %s", e)
                raise
        return added

    def get_forecasts(self, city, limit=4, from_date=None):
        with self.Session() as session:
            stmt = select(WeatherForecast).where(WeatherForecast.city == city)
            if from_date is not None:
                stmt = stmt.where(WeatherForecast.forecast_date >= from_date)
            stmt = stmt.order_by(WeatherForecast.forecast_date.asc()).limit(limit)
            return list(session.execute(stmt).scalars().all())
