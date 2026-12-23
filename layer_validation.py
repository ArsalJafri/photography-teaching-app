"""Run the fixed RT-DETR placement comparison on a separately marked photo set."""
import json
import os
from pathlib import Path
import sys

import face_consensus
from placement_layers import methods, counts, read, reference, score_dataset
from placement_review import render
from semantic_study import infer, load_detector
from vessel_study import stability


def run(folder, labels, output, split='layers'):
    images = {name: folder / name for name in labels}
    output.mkdir(parents=True, exist_ok=False)
    raw = output / 'raw'
    infer(load_detector(Path('fixtures/semantic-models/r18')), images, raw)
    faces = face_consensus.evaluate(images)
    masks = stability(images, raw)
    records = ((name, reference(labels[name]), read(raw / (name+'.json')),
                faces[name], masks[name]) for name in images)
    rows = score_dataset(records, 'layers')
    summary = {method: counts(rows, method) for method in methods('layers')}
    for name, data in [('faces', faces), ('masks', masks), ('scores', rows), ('summary', summary)]:
        (output / (name+'.json')).write_text(json.dumps(data, indent=2)+'\n')
    render(output, [dict(split=split, name=Path(name).stem,
                         path=os.path.relpath(images[name].resolve(), output.resolve()),
                         ref=row['reference'], models={'r18': row})
                    for name, row in rows.items()])
    print(summary)


if __name__ == '__main__':
    run(Path('fixtures/layers-01'), read(Path('subject_layers.json')), Path(sys.argv[1]))
