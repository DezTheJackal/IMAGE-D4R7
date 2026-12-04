import PIL
from PIL import Image
import cv2
import exifread
import pytesseract
from PIL import ImageOps

def extract_exif_data(image_path):
    try:
        with open(image_path, 'rb') as image_file:
            tags = exifread.process_file(image_file)
            return tags
    except Exception as e:
        print(f"Error extracting EXIF data: {e}")
        return None

def analyze_image_content(image_path):
    image = cv2.imread(image_path)
    face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    faces = face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5)
    return faces

def extract_osint_identifiers(image_path):
    try:
        # Text extraction
        text = pytesseract.image_to_string(Image.open(image_path))
        print(f"Extracted text: {text}")

        # Logo extraction
        image = Image.open(image_path)
        image = ImageOps.grayscale(image)
        threshold = 128
        image = image.point(lambda x: 0 if x < threshold else 255)
        contours, _ = cv2.findContours(image, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)
            if w > 100 and h > 100:
                roi = image[y:y+h, x:x+w]
                logo = pytesseract.image_to_string(roi)
                print(f"Extracted logo: {logo}")

        # Other identifier extraction (e.g. QR codes, barcodes)
        # Use libraries like pyzbar or pyocr for QR code and barcode detection
        pass
    except Exception as e:
        print(f"Error extracting OSINT identifiers: {e}")


weather_api.py Code

import requests

def get_weather_data(latitude, longitude, api_key):
    api_url = f'https://api.darksky.net/forecast/{api_key}/{latitude},{longitude}'
    response = requests.get(api_url)
    return response.json()
