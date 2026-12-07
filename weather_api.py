"""IMAGE-D4R7 - historical weather at capture time via Open-Meteo (free, no key).

Uses the archive API, falling back to the forecast API's past-days data for recent
photos (the archive lags a few days). Replaces Dark Sky, whose API was shut down.
"""
import requests

TIMEOUT = 15
HOURLY = "temperature_2m,precipitation,cloud_cover,wind_speed_10m,weather_code"
URLS = ("https://archive-api.open-meteo.com/v1/archive",
        "https://api.open-meteo.com/v1/forecast")
WMO = {0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
       45: "Fog", 48: "Rime fog", 51: "Light drizzle", 53: "Drizzle",
       55: "Dense drizzle", 56: "Freezing drizzle", 57: "Heavy freezing drizzle",
       61: "Light rain", 63: "Rain", 65: "Heavy rain", 66: "Freezing rain",
       67: "Heavy freezing rain", 71: "Light snow", 73: "Snow", 75: "Heavy snow",
       77: "Snow grains", 80: "Light showers", 81: "Showers", 82: "Violent showers",
       85: "Light snow showers", 86: "Heavy snow showers", 95: "Thunderstorm",
       96: "Thunderstorm with hail", 99: "Thunderstorm with heavy hail"}


def _fetch(url, lat, lon, day):
    """Return Open-Meteo hourly data for one day (local time of the location)."""
    r = requests.get(url, params={"latitude": lat, "longitude": lon, "start_date": day,
                                  "end_date": day, "timezone": "auto", "hourly": HOURLY},
                     timeout=TIMEOUT)
    r.raise_for_status()
    return r.json()["hourly"]


def get_weather(lat, lon, when):
    """Return weather dict for the hour of `when` (datetime), or None."""
    day, hour = when.strftime("%Y-%m-%d"), when.hour
    for url in URLS:
        try:
            h = _fetch(url, lat, lon, day)
            if h["temperature_2m"][hour] is None:
                continue  # no data for that hour on this endpoint yet; try the next
        except (requests.RequestException, KeyError, IndexError, ValueError) as exc:
            print(f"  [!] Weather lookup failed ({url.split('/')[2]}): {exc}")
            continue
        code = h["weather_code"][hour]
        return {"time": h["time"][hour],
                "conditions": WMO.get(code, f"code {code}"),
                "temperature (C)": h["temperature_2m"][hour],
                "precipitation (mm)": h["precipitation"][hour],
                "cloud cover (%)": h["cloud_cover"][hour],
                "wind speed (km/h)": h["wind_speed_10m"][hour]}
    print("  [!] No weather data available for that date and place.")
    return None
