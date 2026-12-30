# Photography Teaching App

## Photo Study

Double-click **Photo Study.command** on a Mac with the project environment installed. Keep its Terminal window open and press Control-C to stop. For a fixed local address run `.venv/bin/python local_app.py` and visit [Photo Study](http://127.0.0.1:8765/).

Choose or drop one upright or EXIF-rotated SDR JPEG, PNG or still WebP. The app accepts up to 25 MiB and 24 million pixels. Each side must be at least 96 pixels and the longest side can be up to 12 times the shortest. Export HEIC, RAW, HDR and animated files as still SDR images first. For screenshots, use **Adjust photo frame** to exclude surrounding controls by dragging or entering pixel edges. **Full frame** restores the original bounds when applied.

The player opens the available comparisons automatically. Use the tabs to change lessons, **Original** to compare, and **See the evidence** for measurements. Color and light are measured on the selected raster. The grid uses a red detail when supported. A trace suggests a possible visual relationship. These experimental interpretations can change with framing or resizing. There is no automatic subject identification, ranking or inference of camera settings.

The app listens on this Mac only. Photo bytes go to the local Python process for analysis, with no upload storage or access log. The browser holds the current photo until you choose **New photo** or leave. The two optional curated collections use the existing local `results/ten-techniques-05` and `results/connected-lessons-01` exports. A checkout without those files still supports uploads.

## Validation tools

The local probe measures rendered brightness and subject placement from reviewed coordinates.

### Environment and validation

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

## Local evaluation pilot

Run `python collect.py prepare` to save the reviewed crops, full inputs and annotations under `results/pilot/`. The face coordinates use crop-local pixels. Keep all derivatives of a source in one evaluation group.

Run `python collect.py vision` on macOS with Swift and Apple Vision available. Run `python collect.py model` with the local Gemma 4 12B MLX model available through LM Studio on 127.0.0.1:1234. Both read the same reviewed PNG crops. Repeat both collection steps after changing the inputs.

Run `python evaluate.py` to score the saved responses offline. Open `results/pilot/pilot.md` for overlays or `scores.json` for coordinates and measurements. The summary uses the first occurrence of each distinct crop. Frame proposals are scored separately on the full screenshots. The pilot compares counts against reviewed visible faces. Inspect the linked boxes to confirm correspondence. All proposals require review.

## Commons evaluation

`commons.json` records the 50 source pages, artists, licenses, thumbnail URLs, file hashes, visual review labels and fixed split. Keep the downloaded thumbnails under `fixtures/commons/<id>.jpg`. The probe checks SHA-256 before rendering. The reviewed points use thousandths of the upright image width and height. Each source has one split, including its simulated viewport.

Use the same local detector setup as the pilot. Run the following stages for `tune`, then repeat them for `held` in the same order.

```sh
python benchmark.py prepare tune
python benchmark.py vision tune
python benchmark.py model tune
python benchmark.py score tune
```

Scoring reads cached results in `results/commons/`. Keep the model and detector settings fixed within one run. For a fresh experiment use a new results directory by archiving the previous run first. The scoring step checks each response against its rendered input hash. The tuning step freezes the best of 5%, 4% and 6% on the reviewed single-face labels, preferring the first value on ties.

Open `tune.md` and `held.md` for overlays. Each split's JSON contains the numeric evidence. A detector box must contain the reviewed center to match. Ambiguous scenes have no exact face count. On clear single faces, agreement compares the proposed vertical third or neither against the visual label. Multiple detections, partial faces and ambiguous scenes require review. The labels are visual estimates from one review pass. No claim is released by this benchmark.

## Controlled placement and foreground experiments

After the local click review, run `python controlled_crops.py prepare`, then the same command with `vision`, `model` and `score`. Use the Commons detector setup. Each eligible source yields three equal-width crops at integer thirds and center. Open `results/commons/placements.md` to inspect the overlays. Source photos and clicks stay local.

For brightness run `python foreground.py prepare`, `python foreground.py collect` (macOS Vision), and `python foreground.py score`. Inspect `results/foreground/brightness.md`. The mask is an instance-label image sampled at native photo dimensions using nearest neighbors. A sole detected instance is compared against all other pixels. The reference patches use separate measurements. The coordinates in `tone_targets.json` index a 200 × 200 review image per photo. The cycling checks use the original manifest rectangles.

## Subject proposals and blind review

After the Commons and foreground runs, use `python subject_inputs.py vision` and `python subject_inputs.py model` for the two local collectors. The latter uses the same loopback setup as the earlier pilot. Score cached proposals against the pre-existing detail pairs with `python subjects.py score`.

Generate the blind review with `python subjects.py review` and open `results/commons/subjects.html`. Mark the first detail that draws attention, optionally adding a background point. Competing subjects, no focal point and uncertainty are valid responses. Run `python subjects.py score --answers /path/to/subject-answers.json` on the export. The reviewer report lives in `results/subjects/reviewer/`. Reference scores live separately in `results/subjects/reference/`. Paired scores measure geometric separation only. Tone uses clicked patches, with half-width and half-height of floor(image dimension / 400) pixels around the selected pixel, clipped to the photo.

After scoring the blind subject export, run `python subject_review.py`. Open `results/subjects/comparison.html` to compare reviewed patches, detector coverage and one-pixel sensitivity. Each patch moves independently by up to one pixel per axis. Only valid pairs contribute. The check is exploratory and does not change the recorded marks.

## Automatic lesson preview

Run `python lessons.py` after preparing the Commons images and open `results/lessons/index.html`. Run `python lesson_stability.py` for simulated JPEG quality 85 and half-size checks on this set. The output includes `measurements.json` and `stability.json`. For other local SDR photos, pass paths and a new output directory, for example `python lessons.py sample.jpg --out results/sample`.

This research preview locates brightness and red/green relationships using pixels alone. Comparisons are local to the marked patches. The trial rules describe neither subject identity nor photographic intent. Keep images and generated pages local. Source credits are in `commons.json`.

Gold dots mark experimental composition traces. With the pilot crops available, the gallery starts with the circular doorway. The white line follows a fitted inner arc or a transition to a more colorful, softer lower band. A band can suggest depth. The analyzer cannot establish physical distance. Keep the pre-annotated pagoda out of the gallery. Run `python trace_evaluation.py` with the pilot, screenshot fixtures and Commons set present to save original and simulated paths in `results/trace-evaluation.json`. Distances measure repeatability in original pixels, not recognition accuracy.

The preview animates two equal-scale alternate crops around a measured red accent when both fit. Color returns first around the measured red and green patches as contrast rises. Light isolates the contrast change. Drag the slider to compare, use Original for the full input, or reveal the guide to inspect the sampled locations. Reduced-motion preferences disable autoplay.
