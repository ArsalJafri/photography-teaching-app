"""Build the local subject comparison from scored blind review and reference sets."""
from collections import Counter
from itertools import product
import json

from PIL import Image, ImageDraw

from photo_probe import render, tone
from subject_inputs import OUT, FOLDER
from subjects import ENGINES


def coverage(cases, engine):
    totals = dict(covered=0, separated=0, none=0, multiple=0)
    for case in cases:
        status = case[engine]["status"]
        if case["choice"] == "single":
            totals["covered"] += status in ("separated", "subject_only", "includes_background")
            totals["separated"] += status == "separated"
        elif case["choice"] in ("none", "multiple") and status == "unreviewed":
            totals[case["choice"]] += 1
    return totals


def shifted_differences(y, subject, background):
    """Test individual pixel sensitivity without changing the original measurements."""
    def nearby(rect):
        left, top, right, bottom = rect
        return [[left+x, top+y, right+x, bottom+y] for x, y in product((-1, 0, 1), repeat=2)]

    crop = [0, 0, y.shape[1], y.shape[0]]
    differences = []
    for a, b in product(nearby(subject), nearby(background)):
        result = tone(y, dict(subject=a, background=b), crop)
        if result["status"] == "ok":
            differences.append(result["difference"])
    return differences


def magnify(image, rect, path):
    x0, y0, x1, y1 = rect
    x, y = (x0+x1)//2, (y0+y1)//2
    left, top = max(0, x-17), max(0, y-17)
    area = image.crop((left, top, min(x+18, image.width), min(y+18, image.height)))
    zoom = area.resize((area.width*10, area.height*10), Image.Resampling.NEAREST)
    ImageDraw.Draw(zoom).rectangle(((x0-left)*10, (y0-top)*10, (x1-left)*10-1, (y1-top)*10-1),
                                   outline="cyan", width=2)
    zoom.save(path)


def panel(row, title):
    name = row["name"]
    values = row["tone"]
    width, height = row["size"]
    markers = []
    for key in ("subject", "background"):
        x0, y0, x1, y1 = values[key]
        markers.append(f'<span class="{key}" style="left:{(x0+x1)/(2*width):.4%};'
                       f'top:{(y0+y1)/(2*height):.4%}"></span>')
    return f"""<article><h3>{title}</h3><div><img src="../commons/{name}.png"
        alt="Photo {name}">{''.join(markers)}</div>
        <p>Subject {values['subject_y']:.4f} · Background {values['background_y']:.4f}</p>
        <strong>{values['difference']:+.4f} · Subject patch is {values['direction']}</strong></article>"""


def main():
    cases = json.loads((FOLDER / "reviewer/subjects.json").read_text())["cases"]
    reference = json.loads((FOLDER / "reference/subjects.json").read_text())["cases"]
    baseline = {row["name"]: row for row in reference}
    counts = Counter(row["choice"] for row in cases)
    pairs = [r for r in cases if "tone" in r]
    stats = {e: coverage(cases, e) for e in ENGINES}
    lines = ["""<!doctype html><html lang="en"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>Subject review results</title>
    <style>
    body{margin:4vw auto;padding:0 4vw;max-width:1050px;background:#f7f6ef;color:#14362c;font:16px/1.5 system-ui}
    h1,h2{font:normal 36px Georgia;margin-bottom:12px}h2{font-size:28px}
    section{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(360px,100%),1fr));gap:16px}
    article{background:white;padding:18px;border-radius:12px}h3{margin-top:0}
    div{position:relative;line-height:0}img{width:100%}
    span{position:absolute;width:13px;height:13px;border:3px solid #fff238;box-shadow:0 0 0 1px #222;
    border-radius:50%;transform:translate(-50%,-50%)}.background{border-color:#ff81de}
    table{width:100%;border-collapse:collapse}td,th{padding:10px 4px;text-align:left;border-bottom:1px solid #cad0c6}
    a{color:#135c45}header{overflow:auto}p{max-width:760px}
    </style><h1>Your subject review</h1>""",
    f"""<p>{counts['single']} single subjects · {counts['multiple']} competing subjects ·
    {counts['none']} without a focal point · {counts['unsure']} unsure</p>
    <header><table><tr><th>Detector</th><th>Covered subject</th><th>Separated pair</th>
    <th>One box on competing scenes</th><th>One box without a focal point</th></tr>"""]
    for engine, name in zip(ENGINES, ("Apple attention", "Apple objectness", "Gemma"), strict=True):
        s = stats[engine]
        lines.append(f"""<tr><td>{name}</td><td>{s['covered']}/{counts['single']}</td>
            <td>{s['separated']}/{len(pairs)}</td><td>{s['multiple']}/{counts['multiple']}</td>
            <td>{s['none']}/{counts['none']}</td></tr>""")
    lines.append("""</table></header><p>Coverage means one box included the entire clicked patch.
    Separation also requires that it excluded the background patch.</p>
    <h2>Brightness at the selected points</h2>
    <p>Yellow marks the subject and pink marks the background. Each value is median
    relative luminance on a 0–1 scale. The difference compares just those two small patches.</p>""")
    checks = {}
    for row in sorted(pairs, key=lambda r: "tone" not in baseline[r["name"]]):
        name = row["name"]
        original = baseline[name]
        image, y = render(OUT / (name+".png"), {"rendering": []})
        row["size"] = original["size"] = image.size
        differences = shifted_differences(y, **row["regions"])
        checks[name] = dict(low=min(differences), high=max(differences), comparisons=len(differences))
        lines.extend(["<section>", panel(row, f"{name} · Your marks")])
        if "tone" in original:
            lines.append(panel(original, "Earlier reference marks"))
        lines.append(f"""</section><p>Moving each mark by up to one pixel in each direction
            gave differences from {min(differences):+.4f} to {max(differences):+.4f}.</p>""")
        if min(differences) < -1e-6 and max(differences) > 1e-6:
            lines.append("<p><b>Direction changes with a one-pixel shift.</b> The cyan outlines "
                         "show the sampled areas at 10× magnification.</p><section>")
            for key, rect in row["regions"].items():
                filename = f"{name}-{key}-detail.png"
                magnify(image, rect, FOLDER / filename)
                lines.append(f'<article><h3>{key.title()}</h3><img src="{filename}" alt="{key} detail"></article>')
            lines.append("</section>")
    lines.append('<p><a href="reviewer/subjects.md">All proposal overlays</a></p></html>')
    (FOLDER / "comparison.html").write_text("\n".join(lines), encoding="utf-8")
    output = dict(choices=counts, detectors=stats, pixel_sensitivity=checks)
    (FOLDER / "comparison.json").write_text(json.dumps(output, indent=2))
    print(output)


if __name__ == "__main__":
    main()
