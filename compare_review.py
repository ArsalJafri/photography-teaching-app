"""Compare local reviewer clicks to cached proposals without changing calibration."""

from collections import Counter
from html import escape
import json
from statistics import median

from benchmark import OUT
from review_scores import label, score


def compare(case, answer, threshold):
    if case["id"] != answer["id"]:
        raise ValueError("Mismatched photo")
    row = dict(answer, size=case["size"])
    single = answer["choice"] == "single"
    if single:
        point = answer["measurement"]["anchor"]
        row["placement"] = label(point, case["size"], threshold)
    for engine in ("vision", "model"):
        boxes = case[engine]["boxes"]
        result = dict(count=len(boxes))
        if single:
            reference = dict(size=case["size"], points=[point], review=row["placement"])
            result.update(score(reference, boxes, threshold))
        row[engine] = result
    return row


def overview(rows, engine):
    singles = [row[engine] for row in rows if row["choice"] == "single"]
    matches = [s for s in singles if "agreement" in s]
    return dict(singles=len(singles), matches=len(matches),
                same_placement=sum(s["agreement"] for s in matches),
                median_horizontal_error=median(s["error_x"] for s in matches) if matches else "unavailable")


def card(row, threshold):
    name = escape(row["id"])
    markers = ""
    detail = ""
    title = {"single": "One face", "multiple": "Several faces", "none": "No clear face",
             "unsure": "Unsure"}[row["choice"]]
    if row["choice"] == "single":
        measure = row["measurement"]
        width, height = row["size"]
        x, y = measure["anchor"]
        markers = f'<i style="left:{x/width:.6%};top:{y/height:.6%}"></i>'
        nearest = " and ".join(measure["nearest"])
        gap = (measure["distance"] - threshold) * width
        detail = (f'<p>Your impression <b>{escape(row["impression"])}</b> · '
                  f'Trial label <b>{row["placement"]}</b></p>'
                  f'<p>Your click sits {measure["u"]:.2%} across the photo. '
                  f'Distance to the {nearest} third is {measure["distance"]:.2%} of the width '
                  f'({abs(gap):.1f} px {"outside" if gap > 0 else "inside"} the cutoff).</p>')
    links = []
    for engine, display in (("vision", "Apple Vision"), ("model", "Gemma")):
        result = row[engine]
        value = f'{result["count"]} boxes'
        if result["count"] == 1:
            value = "1 box"
            if "agreement" in result:
                value = result["proposal"]
            elif row["choice"] == "single":
                value = "box missed click"
        links.append(f'<a href="{name}-{engine}.png">{display} · {value}</a>')
    return (f'<article id="{name}"><div><img loading="lazy" src="{name}.png" alt="{name}">{markers}</div>'
            f'<h2>{name} · {title}</h2>{detail}<footer>{" ".join(links)}</footer></article>')


def main():
    held = json.loads((OUT / "held.json").read_text())
    answers = json.loads((OUT / "photo-answers.measured.json").read_text())
    by_id = {answer["id"]: answer for answer in answers}
    threshold = held["threshold"]
    rows = [compare(case, by_id[case["id"]], threshold) for case in held["cases"]]
    results = {engine: overview(rows, engine) for engine in ("vision", "model")}
    output = dict(threshold=threshold, counts=Counter(r["choice"] for r in rows),
                  results=results, photos=rows)
    page = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Your photo review</title>
<style>
body{margin:4vw auto;padding:0 4vw;max-width:1200px;background:#f3f3ec;color:#22352e;font:16px/1.5 system-ui}
h1{font:normal 42px Georgia}h2{font-size:18px}header{max-width:760px;margin-bottom:30px}
main{display:grid;gap:22px;grid-template-columns:repeat(auto-fit,minmax(min(100%,330px),1fr))}
article{padding:16px;background:white;border-radius:14px}div{position:relative;line-height:0}
img{width:100%}div:before,div:after{content:"";position:absolute;top:0;bottom:0;left:33.3333%;
border-left:1px dashed white;filter:drop-shadow(1px 0 1px #222)}div:after{left:66.6667%}
i{position:absolute;z-index:1;transform:translate(-50%,-50%);width:12px;height:12px;border:2px solid #ffff55;
border-radius:50%;box-shadow:0 0 0 1px black}a{color:#145e4c;font-size:14px}footer{display:flex;gap:15px}
</style><header><h1>Your photo review</h1>"""
    page += (f'<p>The yellow circle marks your click. Dashed lines show the vertical thirds. '
             f'The trial labels use a distance of up to {threshold:.0%} of the width. '
             'This is a trial setting, not a grade. The detector links show the original benchmark '
             'overlays, where cyan marks are the earlier estimates and yellow marks are predictions.</p></header><main>')
    rows.sort(key=lambda r: (r["choice"] != "single", r.get("impression") == "unsure"))
    page += "".join(card(row, threshold) for row in rows) + "</main></html>"
    (OUT / "comparison.html").write_text(page, encoding="utf-8")
    (OUT / "comparison.json").write_text(json.dumps(output, indent=2))
    print(results)


if __name__ == "__main__":
    main()
