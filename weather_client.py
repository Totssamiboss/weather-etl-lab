from collections import Counter
from datetime import datetime
import logging
import requests

logger = logging.getLogger(__name__)


class WeatherAPIError(Exception):
    pass


class WeatherClient:
    def __init__(self, api_key, base_url="https://api.openweathermap.org/data/2.5/forecast", timeout=10):
        self.api_key = api_key.strip() if api_key else ""
        self.base_url = base_url
        self.timeout = timeout

    def get_aggregated_forecast(self, city, lat=None, lon=None):
        if not self.api_key:
            raise WeatherAPIError("Не указан WEATHER_API_KEY в файле .env")

        params = {
            "appid": self.api_key,
            "units": "metric",
            "lang": "ru",
        }
        if lat is not None and lon is not None:
            params["lat"] = lat
            params["lon"] = lon
        else:
            params["q"] = city

        try:
            resp = requests.get(self.base_url, params=params, timeout=self.timeout)
        except requests.exceptions.Timeout:
            raise WeatherAPIError("Превышено время ожидания ответа от OpenWeatherMap")
        except requests.exceptions.ConnectionError:
            raise WeatherAPIError("Нет соединения с сервером OpenWeatherMap")
        except requests.exceptions.RequestException as e:
            raise WeatherAPIError(f"Ошибка сети при запросе погоды: {e}")

        if resp.status_code == 401:
            raise WeatherAPIError("Неверный или еще не активированный API-ключ OpenWeatherMap (401)")
        if resp.status_code == 404:
            raise WeatherAPIError(f"Город '{city}' не найден в OpenWeatherMap (404)")
        if resp.status_code == 429:
            raise WeatherAPIError("Превышен лимит запросов к OpenWeatherMap (429)")
        if resp.status_code != 200:
            raise WeatherAPIError(f"Ошибка API {resp.status_code}: {resp.text}")

        raw_data = resp.json()
        forecasts = self._aggregate(raw_data.get("list", []), city)
        self._validate(forecasts)
        return forecasts

    def _aggregate(self, items, city):
        if not items:
            raise WeatherAPIError("API вернул пустой список прогноза")

        # Группируем 3-часовые точки по датам
        grouped = {}
        for item in items:
            dt_txt = item.get("dt_txt", "")
            if not dt_txt:
                continue
            day = dt_txt.split(" ")[0]
            grouped.setdefault(day, []).append(item)

        # Оставляем сегодня + 3 следующих дня
        target_days = sorted(grouped.keys())[:4]
        result = []

        for day in target_days:
            points = grouped[day]
            t_min = min(p["main"]["temp_min"] for p in points)
            t_max = max(p["main"]["temp_max"] for p in points)
            humidity = int(round(sum(p["main"]["humidity"] for p in points) / len(points)))
            wind = max(p["wind"]["speed"] for p in points)

            # Для описания берем дневное время (12:00 или 15:00), иначе самое частое за день
            noon = next((p for p in points if any(h in p["dt_txt"] for h in ("12:00", "15:00"))), None)
            if noon and noon.get("weather"):
                desc = noon["weather"][0]["description"].capitalize()
            else:
                descs = [p["weather"][0]["description"].capitalize() for p in points if p.get("weather")]
                desc = Counter(descs).most_common(1)[0][0] if descs else "Ясно"

            result.append({
                "city": city,
                "forecast_date": datetime.strptime(day, "%Y-%m-%d").date(),
                "temp_min": round(t_min, 1),
                "temp_max": round(t_max, 1),
                "humidity": humidity,
                "wind_speed": round(wind, 1),
                "description": desc,
            })
        return result

    def _validate(self, forecasts):
        for f in forecasts:
            if not (-90 <= f["temp_min"] <= 60 and -90 <= f["temp_max"] <= 60):
                raise ValueError("Температура выходит за допустимые границы")
            if not (0 <= f["humidity"] <= 100):
                raise ValueError("Влажность должна быть в пределах 0–100%")
