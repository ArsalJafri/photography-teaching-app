"""Local Photo Study server. Uploaded pixels live only for one request."""
import argparse
import base64
import io
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
import webbrowser

from PIL import Image

from lessons import comparisons
from photo_probe import InvalidImage, render

ROOT = Path(__file__).resolve().parent
MAX_BYTES = 25 * 1024 * 1024
MAX_PIXELS = 24_000_000
GALLERIES = {"techniques": "ten-techniques-05", "subjects": "connected-lessons-01"}
BUSY = Lock()


def analyze_photo(data, frame=None):
    if not data or len(data) > MAX_BYTES:
        raise InvalidImage("Choose a photo up to 25 MiB.")
    row = dict(rendering=[], released=False, reviewed=False)
    stream = io.BytesIO(data)
    try:
        with Image.open(stream, formats=("JPEG", "PNG", "WEBP")) as header:
            if header.width * header.height > MAX_PIXELS:
                raise InvalidImage("Choose a photo up to 24 megapixels.")
        stream.seek(0)
        photo, light = render(stream, row)
    except InvalidImage as error:
        reasons = {
            "hdr_input": "Export the HDR photo as SDR first.",
            "animated_input": "Choose a still frame from the animation.",
            "broken_profile": "Export the photo again with a valid sRGB profile.",
            "untagged_cmyk": "Convert the CMYK photo to sRGB first.",
        }
        raise InvalidImage(reasons.get(str(error), str(error))) from error
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError) as error:
        raise InvalidImage("Choose a readable SDR JPEG, PNG or still WebP photo.") from error

    row["source_size"] = list(photo.size)
    if frame is not None:
        if not isinstance(frame, list) or len(frame) != 4 or not all(type(n) is int for n in frame):
            raise InvalidImage("Invalid photo frame.")
        x, y, right, bottom = frame
        if not (0 <= x < right <= photo.width and 0 <= y < bottom <= photo.height):
            raise InvalidImage("Select a frame inside the photo.")
        photo = photo.crop(frame)
        light = light[y:bottom, x:right]
        row["dimensions"] = list(photo.size)
        row["frame"] = frame
    if min(photo.size) < 96 or max(photo.size) > 12 * min(photo.size):
        raise InvalidImage("Choose a frame at least 96 pixels on each side, up to 12∶1.")
    row.update(comparisons(photo, light))
    buffer = io.BytesIO()
    photo.save(buffer, "PNG", compress_level=1)
    row["image"] = "data:image/png;base64," + base64.b64encode(buffer.getbuffer()).decode("ascii")
    return row


def gallery_files():
    """Only serve assets named in the two curated local exports."""
    files = {}
    for key, folder in GALLERIES.items():
        base = ROOT / "results" / folder
        if not (base / "index.html").is_file():
            continue
        files[f"/{key}/"] = base / "index.html"
        for row in json.loads((base / "measurements.json").read_text()):
            for field in ("image", "comparison"):
                name = row.get(field)
                if name and Path(name).name == name and Path(name).suffix in (".png", ".jpg"):
                    files[f"/{key}/{name}"] = base / name
    return files


class Handler(BaseHTTPRequestHandler):
    timeout = 30

    def log_message(self, *args):
        pass

    def respond(self, code, body, mime="text/plain; charset=utf-8"):
        if isinstance(body, str):
            body = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'none'; img-src 'self' data: blob:; "
                         "connect-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; "
                         "frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(body)

    def local(self):
        return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

    def do_GET(self):
        if not self.local():
            return self.respond(403, "Local access only.")
        if self.path == "/":
            return self.respond(200, self.server.home, "text/html; charset=utf-8")
        path = self.server.files.get(self.path)
        if path is None:
            return self.respond(404, "Unavailable.")
        mime = {".png": "image/png", ".jpg": "image/jpeg", ".html": "text/html; charset=utf-8"}
        content = path.read_bytes()
        if path.suffix == ".html":
            content = content.replace(b"</span>Photo Study</div>",
                                      b'</span><a href="/" style="color:inherit;text-decoration:none" '
                                      b'aria-label="Photo Study home">Photo Study</a></div>', 1)
        self.respond(200, content, mime[path.suffix])

    def do_POST(self):
        if not self.local() or self.headers.get("Origin") != "http://" + self.headers["Host"]:
            return self.respond(403, "Local access only.")
        if self.path != "/study":
            return self.respond(404, "Unavailable.")
        if self.headers.get_content_type() != "application/octet-stream":
            return self.respond(415, "Send one photo.")
        length = self.headers.get("Content-Length", "")
        if not length.isdecimal() or len(length) > 8 or not 0 < int(length) <= MAX_BYTES:
            return self.respond(413, "Choose a photo up to 25 MiB.")
        if not BUSY.acquire(blocking=False):
            return self.respond(409, "Another photo is being analyzed. Wait for it to finish.")
        try:
            try:
                frame = json.loads(self.headers.get("X-Frame", "null"))
            except (ValueError, RecursionError):
                return self.respond(400, "Invalid photo frame.")
            data = self.rfile.read(int(length))
            if len(data) != int(length):
                return self.respond(400, "The upload was incomplete.")
            try:
                row = analyze_photo(data, frame)
            except InvalidImage as error:
                return self.respond(422, str(error))
            self.respond(200, json.dumps(row, allow_nan=False), "application/json")
        finally:
            BUSY.release()


def server(port):
    files = gallery_files()
    template = (ROOT / "lesson_preview.html").read_text()
    upload = (ROOT / "upload.html").read_text()
    if "/subjects/" not in files:
        upload = upload.replace('src="/subjects/photo-18.png"', "")
    for key in GALLERIES:
        upload = upload.replace(f"<!--{key}-->", "" if f"/{key}/" in files else "hidden")
    home = template.replace("<!--UPLOAD-->", upload)
    app = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    app.files = files
    app.home = home.encode()
    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--open", action="store_true", help="Open the local app in your browser")
    args = parser.parse_args()
    with server(args.port) as app:
        url = f"http://127.0.0.1:{app.server_port}/"
        print(f"Photo Study · {url}", flush=True)
        if args.open:
            webbrowser.open(url)
        try:
            app.serve_forever()
        except KeyboardInterrupt:
            print("Photo Study stopped.")
