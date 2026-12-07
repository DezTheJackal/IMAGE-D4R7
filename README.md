<p align="center"><img src="assets/logo.png" width="180" alt="IMAGE-D4R7 logo"></p>

# IMAGE-D4R7

Image and document OSINT toolkit by **DezTheJackal**. Pull location, time, weather, text and metadata out of photos, PDFs and Office documents.

> **Legal:** only analyse images you own or are authorised to analyse.

## Features

| # | Option | What it does |
|---|--------|--------------|
| 1 | Select file | Load an image, PDF or document |
| 2 | EXIF metadata | Camera, software, timestamps, raw GPS tags |
| 3 | GPS + address | Decimal coordinates, map link, reverse-geocoded address |
| 4 | Weather | Historical weather at the capture time and place |
| 5 | Text + QR | OCR text and QR code payloads |
| 6 | Face count | Number of faces (detection only, no recognition) |
| 7 | PDF / document metadata | Author, software, dates, XMP, custom properties, hidden content (see below) |
| 8 | Full report | Runs everything for the loaded file, saves `reports/<name>_report.json` |
| 9 | API key | Optional Google Maps key |

Options 2-6 are for images, option 7 is for documents. The tool detects the file type from its contents, so a renamed file is still handled correctly.

### Document metadata (option 7)

Supports **PDF**, **Word/Excel/PowerPoint** (`.docx .xlsx .pptx` and macro variants), **OpenDocument** (`.odt .ods .odp`) and **legacy Office** (`.doc .xls .ppt`).

- Properties: title, author, last modified by, company, software and version, created/modified dates, revision, edit time, template path, custom properties, XMP.
- Notable findings: VBA macros, tracked changes, comments, hidden sheets, embedded files/objects, external references and hyperlinks, JavaScript and auto-run actions in PDFs, incrementally updated PDFs (earlier versions may be recoverable), encryption.
- Safe on hostile files: XML is parsed with `defusedxml`, ZIP members are size-capped, and control characters are stripped so metadata cannot inject terminal escape codes.

## Install

```bash
pip install -r requirements.txt
sudo apt install tesseract-ocr     # needed for option 5
```

## Usage

```bash
python main.py                  # menu, then pick option 1 to load an image
python main.py photo.jpg        # menu with image preloaded
python main.py photo.jpg --full # full report, no menu
```

## API keys

None required. Geocoding uses OpenStreetMap Nominatim and weather uses Open-Meteo.
For Google geocoding, use menu option 8 or set `GOOGLE_MAPS_API_KEY`.

## Notes

- Most social platforms strip EXIF, so GPS/time only exist on original files.
- EXIF timestamps are camera-local time, which matches Open-Meteo's local-time lookup.

## Licence

Apache 2.0

