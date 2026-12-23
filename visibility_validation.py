"""Use the unchanged two-layer evaluator, keeping visibility notes outside inference."""
from pathlib import Path
import sys

from layer_validation import run
from placement_layers import read


def labels_for_run(records):
    return {name: [category, size, region, focal]
            for name, (category, size, region, focal, note) in records.items()}


if __name__ == '__main__':
    records = read(Path('subject_visibility.json'))
    run(Path('fixtures/visibility-01'), labels_for_run(records), Path(sys.argv[1]))
