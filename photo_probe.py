"""Measure reviewed regions and points on upright SDR images."""

import argparse
import io
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageCms, ImageDraw, ImageOps, UnidentifiedImageError


ABSENT = {"status": "absent"}
CHANNELS = np.arange(256) / 255
LINEAR = np.where(CHANNELS <= .04045, CHANNELS / 12.92, ((CHANNELS + .055) / 1.055) ** 2.4)


class InvalidImage(ValueError):
    pass


def check_png_transfer(path):
    # Pillow drops unrecognized public chunks. Check cICP before pixel data.
    with (io.BytesIO(path.getbuffer()) if isinstance(path, io.BytesIO) else path.open("rb")) as stream:
        stream.seek(8)
        while header := stream.read(8):
            size = int.from_bytes(header[:4], "big")
            kind = header[4:]
            if kind in (b"IDAT", b"IEND"):
                break
            if kind == b"cICP":
                if size != 4:
                    raise InvalidImage("invalid_cicp")
                if stream.read(4)[1:2] in (bytes([16]), bytes([18])):
                    raise InvalidImage("hdr_input")
                break
            stream.seek(size + 4, 1)


def render(path, result):
    with Image.open(path) as source:
        if source.format not in {"JPEG", "PNG", "WEBP"}:
            raise InvalidImage("unsupported_format")
        if getattr(source, "is_animated", False):
            raise InvalidImage("animated_input")
        metadata = source.info.get("xmp", b"")
        if isinstance(metadata, str):
            metadata = metadata.encode()
        if b"hdrgm:" in metadata or b"GainMap" in metadata:
            raise InvalidImage("hdr_input")
        if source.format == "PNG":
            check_png_transfer(path)
        result["format"] = source.format
        image = ImageOps.exif_transpose(source)

    result["dimensions"] = list(image.size)
    alpha = None
    if "A" in image.getbands() or "transparency" in image.info:
        alpha = image.convert("RGBA").getchannel("A")
    if "icc_profile" in image.info:
        profile = image.info["icc_profile"]
        if not profile:
            raise InvalidImage("broken_profile")
        try:
            source_profile = ImageCms.ImageCmsProfile(io.BytesIO(profile))
            space = source_profile.profile.xcolor_space.strip()
            if space == "RGB" and image.mode != "CMYK":
                color = image.convert("RGB")
            elif space == "GRAY" and image.mode in ("L", "LA"):
                color = image.getchannel("L")
            else:
                color = image
            rgb = ImageCms.profileToProfile(color, source_profile,
                                           ImageCms.createProfile("sRGB"), outputMode="RGB")
        except (ImageCms.PyCMSError, OSError, ValueError) as exc:
            raise InvalidImage("broken_profile") from exc
        result["rendering"].append("Embedded ICC profile converted to sRGB")
    else:
        if image.mode == "CMYK":
            raise InvalidImage("untagged_cmyk")
        if image.mode == "I;16":
            gray = np.rint(np.asarray(image) / 257).astype("uint8")
            image = Image.fromarray(gray)
        rgb = image.convert("RGB")
        result["rendering"].append("Assumed sRGB for untagged SDR")
    pixels = np.asarray(rgb)
    y = np.empty(pixels.shape[:2], dtype=float)
    preview = rgb.copy()
    preview.info.clear()
    if alpha is not None:
        result["rendering"].append("Alpha composited over white in linear light")
        opacity = np.asarray(alpha)
    # Work in strips so full-resolution inputs need only one full float plane.
    for top in range(0, rgb.height, 256):
        rows = slice(top, top + 256)
        linear = LINEAR[pixels[rows]]
        if alpha is not None:
            linear = 1 - (1 - linear) * (opacity[rows, :, None] / 255)
            encoded = np.where(linear <= .0031308, 12.92 * linear, 1.055 * linear ** (1/2.4) - .055)
            preview.paste(Image.fromarray(np.rint(encoded * 255).astype("uint8")), (0, top))
        y[rows] = linear @ [.2126, .7152, .0722]
    return preview, y


def coordinates(value, length):
    return isinstance(value, list) and len(value) == length and all(type(v) is int for v in value)


def inside(rect, bounds):
    if not coordinates(rect, 4):
        return False
    left, top, right, bottom = bounds
    x0, y0, x1, y1 = rect
    return left <= x0 < x1 <= right and top <= y0 < y1 <= bottom


def patch(y, rect):
    x0, y0, x1, y1 = rect
    return y[y0:y1, x0:x1]


def histogram(values):
    counts = np.histogram(values, bins=64, range=(0, 1))[0]
    return (counts / values.size).tolist()


def tone(y, regions, crop):
    if not isinstance(regions, dict):
        return {"status": "invalid", "reason": "invalid_regions"}
    a, b = regions.get("subject"), regions.get("background")
    for name, rect in (("subject", a), ("background", b)):
        if rect != ABSENT and not inside(rect, crop):
            return {"status": "invalid", "reason": "invalid_" + name}
    if ABSENT in (a, b):
        return {"status": "uncomparable", "reason": "absent_patch"}
    if max(a[0], b[0]) < min(a[2], b[2]) and max(a[1], b[1]) < min(a[3], b[3]):
        return {"status": "invalid", "reason": "overlapping_regions"}
    return dict(subject=a, background=b, **compare_tone(patch(y, a), patch(y, b)))


def compare_tone(subject_values, background_values):
    subject = float(np.median(subject_values))
    background = float(np.median(background_values))
    difference = subject - background
    direction = "equal"
    if abs(difference) > 1e-6:
        direction = "brighter" if difference > 0 else "darker"
    return dict(status="ok", subject_y=subject,
                background_y=background, difference=difference, direction=direction)


def composition(anchor, crop):
    if anchor == ABSENT:
        return {"status": "uncomparable", "reason": "absent_anchor"}
    left, top, right, bottom = crop
    if not coordinates(anchor, 2) or not (left <= anchor[0] < right and top <= anchor[1] < bottom):
        return {"status": "invalid", "reason": "invalid_anchor"}
    width = right - left
    x = anchor[0] - left
    # Compare integer numerators so a centered anchor gives an exact tie.
    distances = {"left": abs(3*x - width), "right": abs(3*x - 2*width)}
    closest = min(distances.values())
    return dict(status="ok", anchor=anchor, u=x/width, distance=closest/(3*width),
                nearest=[name for name, d in distances.items() if d == closest])


def annotate(image, result):
    draw = ImageDraw.Draw(image)
    left, top, right, bottom = result["crop"]
    pen = max(1, min(right-left, bottom-top) // 400)

    def outline(rect, color):
        x0, y0, x1, y1 = rect
        draw.rectangle((x0, y0, x1-1, y1-1), outline=color, width=min(pen, x1-x0, y1-y0))

    point = result.get("composition", {})
    if point.get("status") == "ok":
        for fraction in (1/3, 2/3):
            x = min(right-1, round(left + (right-left)*fraction))
            y = min(bottom-1, round(top + (bottom-top)*fraction))
            draw.line((x, top, x, bottom-1), fill="white", width=pen)
            draw.line((left, y, right-1, y), fill="white", width=pen)
        draw.circle(point["anchor"], radius=6*pen, outline="yellow", width=2*pen)
        draw.point(point["anchor"], fill="yellow")
    outline(result["crop"], "cyan")
    areas = result.get("tone", {})
    if areas.get("status") == "ok":
        outline(areas["subject"], "yellow")
        outline(areas["background"], "magenta")


def analyze(item, base):
    result = {"rendering": [], "warnings": []}
    if not isinstance(item, dict) or not isinstance(item.get("id"), str) or not item["id"]:
        return dict(result, status="invalid", reason="invalid_id"), None
    result["id"] = item["id"]
    reason = ""
    path = item.get("path")
    status = "invalid"
    if not isinstance(path, str) or not path or Path(path).is_absolute() or "\x00" in path:
        reason = "invalid_path"
    else:
        try:
            image, y = render(base / path, result)
        except InvalidImage as exc:
            reason = str(exc)
        except UnidentifiedImageError:
            reason = "unsupported_or_unreadable"
        except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
            status, reason = "error", "decode_failed"
            result["warnings"].append(str(exc))
    if not reason:
        full = [0, 0, *image.size]
        crop = item.get("crop", full)
        if not inside(crop, full):
            reason = "invalid_crop"
    checks = {"regions": "tone", "anchor": "composition"}
    if reason:
        if reason in {"unsupported_format", "animated_input", "hdr_input", "unsupported_or_unreadable"}:
            result["warnings"].append("Please supply a static SDR JPEG, PNG or WebP export.")
        result.update(status=status, reason=reason)
        for key, name in checks.items():
            if key in item:
                result[name] = dict(status=status, reason=reason)
        return result, None
    result.update(status="ok", crop=crop)
    bins = histogram(y)
    result["histograms"] = {"full": bins, "crop": bins if crop == full else histogram(patch(y, crop))}
    if "regions" in item:
        result["tone"] = tone(y, item["regions"], crop)
    if "anchor" in item:
        result["composition"] = composition(item["anchor"], crop)
    annotate(image, result)
    return result, image


def comparison(results):
    yield "| Variant | Render | Subject Y | Background Y | Difference | Subject | Nearest third | Distance |"
    yield "|---|---|---:|---:|---:|---|---|---:|"
    for result in results:
        name = result.get("id", "—").replace("|", "\\|").replace("\n", " ")
        cells = [name, result.get("reason", "ok")]
        areas = result.get("tone", {})
        if areas.get("status") == "ok":
            cells.extend(f"{areas[k]:.5f}" for k in ("subject_y", "background_y", "difference"))
            cells.append(areas["direction"])
        else:
            cells.extend(["—", "—", "—", areas.get("reason", "—")])
        point = result.get("composition", {})
        if point.get("status") == "ok":
            cells.extend([", ".join(point["nearest"]), f"{point['distance']:.3%}"])
        else:
            cells.extend([point.get("reason", "—"), "—"])
        yield "| " + " | ".join(cells) + " |"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    if not isinstance(manifest, dict) or not isinstance(manifest.get("variants"), list):
        parser.error("Expected an object containing a variants array")
    args.out.mkdir(parents=True, exist_ok=True)
    results = []
    for index, item in enumerate(manifest["variants"], 1):
        result, image = analyze(item, args.manifest.parent)
        if image is not None:
            filename = f"variant-{index:03}.png"
            image.save(args.out / filename)
            result["preview"] = filename
        results.append(result)
    report = json.dumps({"variants": results}, indent=2, ensure_ascii=False)
    (args.out / "report.json").write_text(report + "\n", encoding="utf-8")
    (args.out / "comparison.md").write_text("\n".join(comparison(results)) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
