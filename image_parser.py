"""IMAGE-D4R7 - image analysis: EXIF, GPS, OCR, QR codes, face count."""
from datetime import datetime

import cv2
import exifread
import pytesseract
from PIL import Image


def extract_exif(path):
    """Return {tag: str(value)} for all EXIF tags (thumbnails skipped)."""
    with open(path, "rb") as fh:
        tags = exifread.process_file(fh, details=False)
    return tags


def _to_degrees(values):
    """Convert exifread [deg, min, sec] Ratio list to decimal degrees."""
    d, m, s = (float(v.num) / float(v.den or 1) for v in values)
    return d + m / 60.0 + s / 3600.0


def get_gps(tags):
    """Return (lat, lon) in decimal degrees, or None if no GPS in EXIF."""
    try:
        lat = _to_degrees(tags["GPS GPSLatitude"].values)
        lon = _to_degrees(tags["GPS GPSLongitude"].values)
    except (KeyError, ValueError, ZeroDivisionError):
        return None
    if str(tags.get("GPS GPSLatitudeRef", "N")).strip() == "S":
        lat = -lat
    if str(tags.get("GPS GPSLongitudeRef", "E")).strip() == "W":
        lon = -lon
    return lat, lon


def get_timestamp(tags):
    """Return capture time as datetime (camera-local, no timezone) or None."""
    for key in ("EXIF DateTimeOriginal", "EXIF DateTimeDigitized", "Image DateTime"):
        if key in tags:
            try:
                return datetime.strptime(str(tags[key]), "%Y:%m:%d %H:%M:%S")
            except ValueError:
                continue
    return None


def extract_text(path):
    """OCR the image; returns stripped text (may be empty)."""
    img = Image.open(path).convert("L")
    return pytesseract.image_to_string(img).strip()


def find_qr_codes(path):
    """Return list of decoded QR payloads."""
    img = cv2.imread(path)
    if img is None:
        return []
    ok, decoded, _, _ = cv2.QRCodeDetector().detectAndDecodeMulti(img)
    return [d for d in decoded if d] if ok else []


def count_faces(path):
    """Return number of frontal faces detected (detection only, no recognition)."""
    img = cv2.imread(path)
    if img is None:
        return 0
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    cascade = cv2.CascadeClassifier(
        cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    if cascade.empty():
        raise RuntimeError("Haar cascade missing - install 'opencv-python' "
                           "(not the headless build)")
    return len(cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5))
