import googlemaps

def get_geolocation_data(image_path, api_key):
    gmaps = googlemaps.Client(key=api_key)
    tags = extract_exif_data(image_path)
    if tags is not None:
        latitude = tags['GPSLatitude'].values[0].num
        longitude = tags['GPSLongitude'].values[0].num
        return gmaps.geocode(f'{latitude},{longitude}')
    else:
        # Handle images without EXIF data or GPS coordinates
        return None
