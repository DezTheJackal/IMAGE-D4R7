"""IMAGE-D4R7 - historical weather at capture time via Open-Meteo (free, no key).

Replaces Dark Sky, whose API was shut down.
"""
import requests

TIMEOUT = 15


def get_weather(lat, lon, when):
    """Return weather dict for the hour of `when` (datetime), or None on failure."""
    day = when.strftime("%Y-%m-%d")
    try:
        r = requests.get(
            "https://archive-api.open-meteo.com/v1/archive",
            params={
                "latitude": lat, "longitude": lon,
                "start_date": day, "end_date": day, "timezone": "auto",
                "hourly": "temperature_2m,precipitation,cloud_cover,"
                          "wind_speed_10m,weather_code",
            }, timeout=TIMEOUT)
        r.raise_for_status()
        hourly = r.json()["hourly"]
        i = when.hour
        return {k.replace("_", " "): hourly[k][i]
                for k in hourly if k != "time"} | {"time": hourly["time"][i]}
    except (requests.RequestException, KeyError, IndexError) as exc:
        print(f"  [!] Weather lookup failed: {exc}")
        return None
