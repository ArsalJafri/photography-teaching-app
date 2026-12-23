import json
from pathlib import Path

from PIL import Image

import vessel_study


def test_replay_keeps_transient_files_out_of_predictions(tmp_path, monkeypatch):
    source = tmp_path / 'boat.png'
    Image.new('RGB', (30, 30)).save(source)
    predictions = tmp_path / 'saved'
    predictions.mkdir()
    entry = predictions / 'boat.png.json'
    entry.write_text(json.dumps({'gray': [
        {'label': 'boat', 'score': .9, 'box': [0, 0, 1, 1]}]}))

    def make_mask(command, check):
        path = Path(command[-1])
        assert path.parent != predictions
        Image.new('L', (30, 30), 1).save(path.with_suffix('.pgm'))

    monkeypatch.setattr(vessel_study.subprocess, 'run', make_mask)
    result = vessel_study.run([(predictions, {source.name: source})])
    assert result[source.name]['centroid'] == [.5, .5]
    assert list(predictions.iterdir()) == [entry]
