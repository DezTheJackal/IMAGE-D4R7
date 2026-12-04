# IMAGE-D4R7
Tool Overview

IMAGE-D4R7 is an Open-Source Intelligence (OSINT) tool designed to analyze images uploaded by users and provide a precise location based on the image's metadata and content. The tool will utilize various libraries and APIs to extract information from the image, including:

1. EXIF Data: Extract metadata from the image file, such as camera settings, location, and timestamp.
2. Weather Information: Use APIs to retrieve current and forecasted weather conditions at the extracted location.
3. Image Content Analysis: Utilize computer vision libraries to analyze the image content and extract potential OSINT identifiers, such as text, logos, or faces.
4. Geolocation: Use geocoding libraries to determine the precise location of the image based on the extracted metadata and content analysis.

Tools and Libraries Used

1. Pillow: A Python imaging library used to open, manipulate, and save various image file formats.
2. Exifread: A Python library used to extract EXIF metadata from image files.
3. OpenCV: A computer vision library used for image and video processing, feature detection, and object recognition.
4. Google Maps API: Used to retrieve geocoding data and determine the precise location of the image. Obtain a Google Maps API key by following these steps:
* Go to the Google Cloud Console: https://console.cloud.google.com/
* Create a new project or select an existing one
* Navigate to the API Library page: https://console.cloud.google.com/apis/library
* Search for the Google Maps Geocoding API and click on the result
* Click on the Enable button
* Create a new API key or select an existing one
* Use the API key in the code
5. Dark Sky API: Used to retrieve current and forecasted weather conditions at the extracted location. Obtain a Dark Sky API key by following these steps:
* Go to the Dark Sky API website: https://darksky.net/dev
* Create a new account or log in to an existing one
* Navigate to the API Keys page: https://darksky.net/dev/register
* Click on the Generate API Key button
* Use the API key in the code

Usage

To use the IMAGE-D4R7 tool, simply upload an image to the tool and provide your Google Maps and Dark Sky API keys.

python main.py path/to/image.jpg google_maps_api_key dark_sky_api_key


The tool will output the extracted EXIF metadata, weather information, and geolocation data.
