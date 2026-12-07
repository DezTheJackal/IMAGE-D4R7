#!/usr/bin/env python3
"""IMAGE-D4R7 - image + document OSINT: EXIF, GPS, weather, text, QR, faces, PDF/Office metadata.

Author : DezTheJackal  |  Licence: Apache 2.0
Install: pip install -r requirements.txt   (OCR also needs the tesseract binary)
Usage  : python main.py                      (numbered menu)
         python main.py photo.jpg            (menu, file preloaded)
         python main.py report.pdf --full    (run everything, no menu)
Flags  : --output DIR (report folder)  --timeout SECS (network)  -v (HTTP debug)
Keys   : optional GOOGLE_MAPS_API_KEY env var (falls back to free OpenStreetMap)
"""
import argparse
import json
import logging
import os
import sys
from datetime import datetime

os.environ.setdefault("OPENCV_LOG_LEVEL", "SILENT")  # must be set before cv2 loads

import cv2
from PIL import UnidentifiedImageError

import doc_parser as dp
import geolocation_api
import image_parser as ip
import weather_api

C, G, Y, R, X = "\033[96m", "\033[92m", "\033[93m", "\033[91m", "\033[0m"
NAME_ART = r"""
 _____ __  __          _____ ______      _____  _  _   _____  ______
|_   _|  \/  |   /\   / ____|  ____|    |  __ \| || | |  __ \|____  |
  | | | \  / |  /  \ | |  __| |__ ______| |  | | || |_| |__) |   / /
  | | | |\/| | / /\ \| | |_ |  __|______| |  | |__   _|  _  /   / /
 _| |_| |  | |/ ____ \ |__| | |____     | |__| |  | | | | \ \  / /
|_____|_|  |_/_/    \_\_____|______|    |_____/   |_| |_|  \_\/_/
"""


def _rainbow(text):
    """Colour text with a cyan -> purple -> magenta gradient (truecolor)."""
    lines = text.strip("\n").split("\n")
    width = max(len(l) for l in lines) or 1
    stops = [(0, 240, 255), (123, 92, 255), (255, 43, 214)]
    out = []
    for line in lines:
        row = ""
        for i, ch in enumerate(line):
            t = i / width * 2
            a, b = stops[int(min(t, 1.999))], stops[int(min(t, 1.999)) + 1]
            f = t - int(min(t, 1.999))
            r, g, bl = (int(a[k] + (b[k] - a[k]) * f) for k in range(3))
            row += f"\033[38;2;{r};{g};{bl}m{ch}"
        out.append(row + X)
    return "\n".join(out)


def _logo_art(width=36):
    """Render assets/logo.png as truecolor half-block art; '' if unavailable."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "logo.png")
    try:
        from PIL import Image
        img = Image.open(path).convert("RGBA")
        img = img.crop(img.getchannel("A").getbbox())  # trim transparent margin
        height = round(width * img.height / img.width) // 2 * 2  # even for half-blocks
        img = img.resize((width, height), Image.LANCZOS)
    except Exception:  # missing file or PIL problem: banner still works without logo
        return ""
    px, pad = img.load(), " " * ((69 - width) // 2)
    rows = []
    for y in range(0, height, 2):
        row = pad
        for x in range(width):
            top, bot = px[x, y], px[x, y + 1]
            t, b = top[3] > 128, bot[3] > 128
            if t and b:
                row += "\033[38;2;%d;%d;%dm\033[48;2;%d;%d;%dm\u2580" % (*top[:3], *bot[:3])
            elif t:
                row += "\033[38;2;%d;%d;%dm\u2580" % top[:3]
            elif b:
                row += "\033[38;2;%d;%d;%dm\u2584" % bot[:3]
            else:
                row += " "
            row += X
        rows.append(row)
    return "\n".join(rows) + "\n"


BANNER = (
    "\n" + _logo_art() + "\n" + _rainbow(NAME_ART) + "\n"
    f"  {Y}[ Image OSINT toolkit ]{X}  {C}v2.0{X}  {G}by DezTheJackal{X}\n"
    f"  {R}Legal: use only on images you own or are authorised to analyse.{X}\n"
)
MENU = f"""
  {G}[1]{X} Select file (image, PDF or document)
  {G}[2]{X} EXIF metadata              {Y}(image){X}
  {G}[3]{X} GPS coordinates + address  {Y}(image){X}
  {G}[4]{X} Weather at capture time    {Y}(image){X}
  {G}[5]{X} Text (OCR) + QR codes      {Y}(image){X}
  {G}[6]{X} Face count                 {Y}(image){X}
  {G}[7]{X} PDF / document metadata    {Y}(PDF, Office, ODF){X}
  {G}[8]{X} Full report (everything for this file, saved to JSON)
  {G}[9]{X} Set Google Maps API key (optional)
  {G}[0]{X} Exit
"""


class Session:
    """Holds the current file (image or document) so each menu option is independent."""

    def __init__(self, path=None, output="reports"):
        self.path = self.kind = None
        self.output_dir = output
        self.google_key = os.environ.get("GOOGLE_MAPS_API_KEY")
        self.tags = {}
        if path:
            self.load(path)

    def load(self, path):
        path = os.path.expanduser(path.strip().strip("'\""))
        if not os.path.isfile(path):
            print(f"  {R}[!] File not found: {path}{X}")
            return False
        try:
            if dp.is_document(path):
                kind = "document"
            elif ip.is_image(path):
                kind = "image"
            else:
                print(f"  {R}[!] Unsupported file: need an image, PDF or Office/ODF document.{X}")
                return False
            self.tags = ip.extract_exif(path) if kind == "image" else {}
        except OSError as exc:
            print(f"  {R}[!] Cannot read file: {exc}{X}")
            return False
        self.path, self.kind = path, kind
        print(f"  {G}[+] Loaded {kind}: {path}{X}")
        return True

    def need_file(self, kind=None):
        """True if a file (of the required kind, if given) is loaded; else explain."""
        if not self.path:
            print(f"  {Y}[!] No file loaded - choose option 1 first.{X}")
        elif kind and self.kind != kind:
            art = {"image": "an image", "document": "a document"}
            print(f"  {Y}[!] This option needs {art[kind]}; loaded file is {art[self.kind]}.{X}")
        else:
            return True
        return False

    # -- actions; each returns a JSON-serialisable result ------------------
    def exif(self):
        data = {k: str(v) for k, v in self.tags.items()
                if not k.startswith(("Thumbnail", "JPEGThumbnail", "EXIF MakerNote"))}
        if not data:
            print("  No EXIF metadata found (stripped or non-JPEG/TIFF).")
        for k, v in sorted(data.items()):
            print(f"  {k:<32} {dp.clean(v)[:80]}")
        return data

    def gps(self):
        coords = ip.get_gps(self.tags)
        if not coords:
            print("  No GPS data in EXIF.")
            return None
        if ip.is_null_island(coords):
            print("  GPS tag is 0,0 - the camera had no fix, so this is not a real location.")
            return {"lat": 0.0, "lon": 0.0, "warning": "null island - no GPS fix"}
        lat, lon = coords
        print(f"  Coordinates : {lat:.6f}, {lon:.6f}")
        print(f"  Map         : https://www.openstreetmap.org/?mlat={lat}&mlon={lon}#map=17/{lat}/{lon}")
        geo = geolocation_api.reverse_geocode(lat, lon, self.google_key)
        if geo:
            print(f"  Address     : {geo['address']}  ({geo['source']})")
        return {"lat": lat, "lon": lon, "geocode": geo}

    def weather(self):
        coords, when = ip.get_gps(self.tags), ip.get_timestamp(self.tags)
        if not coords or ip.is_null_island(coords) or not when:
            print("  Needs a real GPS fix and a capture timestamp in EXIF.")
            return None
        wx = weather_api.get_weather(*coords, when)
        if wx:
            for k, v in wx.items():
                print(f"  {k:<20} {v}")
        return wx

    def text(self):
        try:
            txt = ip.extract_text(self.path)
        except UnidentifiedImageError:
            print(f"  {R}[!] Pillow cannot decode this image (HEIC? convert to JPG first).{X}")
            txt = None
        except Exception as exc:  # pytesseract raises varied errors if binary missing
            print(f"  {R}[!] OCR failed (is tesseract installed?): {exc}{X}")
            txt = None
        qr = ip.find_qr_codes(self.path)
        print(f"  Text : {txt or '(none found)'}")
        print(f"  QR   : {qr or '(none found)'}")
        return {"text": txt, "qr": qr}

    def faces(self):
        try:
            n = ip.count_faces(self.path)
        except (RuntimeError, cv2.error) as exc:
            print(f"  {R}[!] Face detection unavailable: {exc}{X}")
            return None
        print(f"  Faces detected: {n}")
        return n

    def docmeta(self):
        try:
            res = dp.get_doc_metadata(self.path)
        except dp.MetadataError as exc:
            print(f"  {R}[!] Cannot read document metadata: {exc}{X}")
            return None
        print(f"  Format: {res['format']}")
        for title, items in res["sections"].items():
            print(f"\n  {C}{title}{X}")
            if not items:
                print("  (none)")
            for k, v in items.items():
                print(f"  {k:<28} {v if len(str(v)) <= 90 else str(v)[:87] + '...'}")
        if res["flags"]:
            print(f"\n  {Y}Notable findings{X}")
            for flag in res["flags"]:
                print(f"  {Y}*{X} {flag}")
        return res

    def full(self):
        report = {"file": self.path, "generated": datetime.now().isoformat(timespec="seconds")}
        steps = ("docmeta",) if self.kind == "document" else ("exif", "gps", "weather", "text", "faces")
        for name in steps:
            print(f"\n{C}--- {name.upper()} ---{X}")
            report[name] = getattr(self, name)()
        os.makedirs(self.output_dir, exist_ok=True)
        out = os.path.join(self.output_dir, f"{os.path.splitext(os.path.basename(self.path))[0]}_report.json")
        with open(out, "w", encoding="utf-8") as fh:
            json.dump(report, fh, indent=2, default=str)
        print(f"\n  {G}[+] Report saved: {out}{X}")


def ask(prompt):
    """input() that returns None instead of raising on Ctrl-C / closed stdin."""
    try:
        return input(prompt)
    except (EOFError, KeyboardInterrupt):
        print()
        return None


def run_menu(s):
    actions = {"2": s.exif, "3": s.gps, "4": s.weather, "5": s.text, "6": s.faces,
               "7": s.docmeta, "8": s.full}
    needs = {"2": "image", "3": "image", "4": "image", "5": "image", "6": "image",
             "7": "document", "8": None}
    while True:
        print(MENU)
        print(f"  File: {s.path or '(none)'}" + (f" [{s.kind}]" if s.kind else ""))
        choice = ask(f"\n  {C}Select option > {X}")
        if choice is None or choice.strip() == "0":
            return
        choice = choice.strip()
        if choice == "1":
            path = ask("  File path (image, PDF or document): ")
            if path and path.strip():
                s.load(path)
        elif choice == "9":
            key = ask("  Google Maps API key (blank = use OpenStreetMap): ")
            if key is not None:
                s.google_key = key.strip() or None
        elif choice in actions:
            if s.need_file(needs[choice]):
                print()
                actions[choice]()
        else:
            print(f"  {Y}[!] Invalid option.{X}")


def main():
    ap = argparse.ArgumentParser(description="IMAGE-D4R7 image and document OSINT toolkit")
    ap.add_argument("file", nargs="?", help="image, PDF or document to preload")
    ap.add_argument("--full", action="store_true", help="run full report and exit")
    ap.add_argument("--output", default="reports",
                    help="folder for JSON reports (default: reports)")
    ap.add_argument("--timeout", type=int, default=15,
                    help="network timeout in seconds (default: 15)")
    ap.add_argument("-v", "--verbose", action="store_true",
                    help="show HTTP request debug output")
    args = ap.parse_args()
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.WARNING,
                        format="  [debug] %(name)s: %(message)s")
    logging.getLogger("PIL").setLevel(logging.WARNING)  # drop image-decoder noise
    geolocation_api.TIMEOUT = weather_api.TIMEOUT = args.timeout

    print(BANNER)
    s = Session(args.file, args.output)
    if args.full:
        if not s.path:
            sys.exit("--full needs a valid file path")
        s.full()
    else:
        run_menu(s)


if __name__ == "__main__":
    main()
