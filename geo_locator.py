import logging
import requests

logger = logging.getLogger(__name__)


class GeoLocator:
    def __init__(self, primary_url="https://ipinfo.io/json", fallback_city="Moscow", timeout=5):
        self.primary_url = primary_url
        self.fallback_city = fallback_city
        self.timeout = timeout

    def get_location(self):
        # Сначала пробуем основной гео-сервис
        try:
            resp = requests.get(
                self.primary_url,
                timeout=self.timeout,
                headers={"User-Agent": "curl/8.0"},
            )
            if resp.status_code == 200:
                data = resp.json()
                city = data.get("city")
                loc = data.get("loc")
                if city and loc and "," in loc:
                    lat, lon = map(float, loc.split(","))
                    return city, lat, lon
            elif resp.status_code == 429:
                logger.warning("Превышен лимит запросов к %s", self.primary_url)
        except (requests.exceptions.RequestException, ValueError) as e:
            logger.warning("Ошибка основного сервиса геолокации: %s", e)

        # Запасной вариант через ip-api.com
        try:
            resp = requests.get("http://ip-api.com/json/", timeout=self.timeout)
            if resp.status_code == 200:
                data = resp.json()
                city = data.get("city")
                if city:
                    lat = data.get("lat")
                    lon = data.get("lon")
                    return (
                        city,
                        float(lat) if lat is not None else None,
                        float(lon) if lon is not None else None,
                    )
        except (requests.exceptions.RequestException, ValueError) as e:
            logger.warning("Ошибка резервного сервиса геолокации: %s", e)

        # Если оба сервиса недоступны, берем город из настроек
        logger.warning("Используется город по умолчанию: %s", self.fallback_city)
        return self.fallback_city, None, None
