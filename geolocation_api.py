"""IMAGE-D4R7 - reverse geocoding. Google if a key is set, else free OpenStreetMap Nominatim."""
import requests

TIMEOUT = 15


def reverse_geocode(lat, lon, google_key=None):
    """Return {'source', 'address'} for the coordinates, or None on failure."""
    try:
        if google_key:
            r = requests.get(
                "https://maps.googleapis.com/maps/api/geocode/json",
                params={"latlng": f"{lat},{lon}", "key": google_key}, timeout=TIMEOUT)
            r.raise_for_status()
            results = r.json().get("results") or []
            if results:
                return {"source": "Google Maps",
                        "address": results[0]["formatted_address"]}
        r = requests.get(
            "https://nominatim.openstreetmap.org/reverse",
            params={"lat": lat, "lon": lon, "format": "jsonv2"},
            headers={"User-Agent": "IMAGE-D4R7/2.0 (DezTheJackal)"}, timeout=TIMEOUT)
        r.raise_for_status()
        name = r.json().get("display_name")
        return {"source": "OpenStreetMap", "address": name} if name else None
    except requests.RequestException as exc:
        print(f"  [!] Geocoding failed: {exc}")
        return None
