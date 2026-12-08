import argparse
import logging
import os
import sys
from dotenv import load_dotenv
from sqlalchemy.exc import SQLAlchemyError

from geo_locator import GeoLocator
from weather_client import WeatherClient, WeatherAPIError
from db_models import DatabaseManager
from exporter import MarkdownExporter


def main():
    # Переключаем вывод консоли в UTF-8, чтобы на Windows не ломалась кириллица
    if sys.stdout and hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass

    load_dotenv()

    log_level = os.getenv("LOG_LEVEL", "WARNING").upper()
    logging.basicConfig(
        level=getattr(logging, log_level, logging.WARNING),
        format="%(levelname)s: %(message)s",
    )

    parser = argparse.ArgumentParser(description="Сбор прогноза погоды и выгрузка в Markdown")
    parser.add_argument("--city", type=str, default=None, help="Указать город вручную")
    parser.add_argument("--output", type=str, default=os.getenv("OUTPUT_FILE", "weather_report.md"))
    args = parser.parse_args()

    api_key = os.getenv("WEATHER_API_KEY", "")
    weather_url = os.getenv("WEATHER_API_BASE_URL", "https://api.openweathermap.org/data/2.5/forecast")
    geo_url = os.getenv("GEO_API_URL", "https://ipinfo.io/json")
    fallback_city = os.getenv("GEO_API_FALLBACK_CITY", "Moscow")
    db_url = os.getenv("DB_URL", "sqlite:///weather_lab.db")
    db_user = os.getenv("DB_USER") or None
    db_password = os.getenv("DB_PASSWORD") or None

    print("\n--- Запуск сбора прогноза погоды ---")

    # 1. Определение города и координат
    if args.city:
        city, lat, lon = args.city, None, None
        print(f"[1/4] Город указан вручную: {city}")
    else:
        locator = GeoLocator(primary_url=geo_url, fallback_city=fallback_city)
        city, lat, lon = locator.get_location()
        coords_str = f"{lat:.4f}, {lon:.4f}" if lat is not None and lon is not None else "не определены"
        print(f"[1/4] Локация определена: {city} (координаты: {coords_str})")

    # 2. Запрос и агрегация прогноза
    client = WeatherClient(api_key=api_key, base_url=weather_url)
    try:
        forecasts = client.get_aggregated_forecast(city=city, lat=lat, lon=lon)
    except (WeatherAPIError, ValueError) as e:
        print(f"Ошибка получения прогноза: {e}")
        return 1
    print(f"[2/4] Прогноз погоды получен: {len(forecasts)} дня(ей)")

    # 3. Сохранение в SQLite
    try:
        db = DatabaseManager(db_url=db_url, user=db_user, password=db_password)
        saved_count = db.save_forecasts(forecasts)
        first_date = forecasts[0]["forecast_date"] if forecasts else None
        db_records = db.get_forecasts(city=city, limit=4, from_date=first_date)
    except SQLAlchemyError as e:
        print(f"Ошибка при работе с базой данных: {e}")
        return 1
    print(f"[3/4] Данные сохранены в БД: добавлено {saved_count} новых записей")

    # 4. Выгрузка в Markdown
    exporter = MarkdownExporter(output_filepath=args.output)
    report_path, report_content = exporter.export(city=city, forecasts=db_records)
    print(f"[4/4] Отчет выгружен в файл: {report_path}")

    start_date = db_records[0].forecast_date.strftime("%Y-%m-%d") if db_records else "-"
    end_date = db_records[-1].forecast_date.strftime("%Y-%m-%d") if db_records else "-"
    coords_display = f"{lat:.4f}, {lon:.4f}" if lat is not None and lon is not None else "не определены (fallback)"
    abs_report_path = os.path.abspath(report_path)

    print("\n" + "=" * 65)
    print("                        ИТОГОВЫЙ ОТЧЕТ")
    print("=" * 65)
    print(f"Город                   : {city}")
    print(f"Координаты              : {coords_display}")
    print(f"Даты прогноза           : {start_date} – {end_date}")
    print(f"Количество записей в БД : {len(db_records)}")
    print(f"Путь к выходному файлу  : {abs_report_path}")
    print("-" * 65)
    print(report_content.strip())
    print("=" * 65 + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
