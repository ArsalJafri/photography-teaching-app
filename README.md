# Photography Teaching App

The local probe measures rendered brightness and subject placement from reviewed coordinates. It accepts SDR JPEG, PNG and static WebP files.

## Run locally

Use Python 3.12. Extract the local archive into `fixtures/` so that `fixtures/Photography_Teaching_App_Test_Images/` contains the cycling and screenshot folders. Keep the archive, photos and reports local.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
python -m photo_probe manifest.json --out results/
```

Open `results/comparison.md` for the table and `results/report.json` for full-precision measurements, histograms and preview filenames. The cyan boundary marks the reviewed frame. Yellow marks the subject or anchor, magenta marks the background, and white lines show thirds.

## Manifest

Each variant in `manifest.json` has an ID and a path relative to the manifest. Coordinates refer to the upright full image. Crop and patch rectangles exclude the right and bottom edges. Omit a check to skip it. Use `{"status":"absent"}` in place of a reviewed missing patch or anchor. The probe reports the affected check as uncomparable.

The [cycling photograph](https://commons.wikimedia.org/wiki/File:Cycling_(panning)_-_Flickr_-_d26b73.jpg) is by d26b73, CC BY 2.0.
