"""Build a local second review with hidden names, labels and scores."""
import base64
import json
import sys
from hashlib import sha256
from pathlib import Path

from repeat_review import ROOT, SOURCES, read


def packet(rows):
    changed = [k for k,v in rows.items() if v['original'] != v['repeat']]
    clear = [k for k,v in rows.items() if v['original_hit'] and v['repeat_hit']]
    controls = [k for k,v in rows.items() if v['choice'] == 'neither']
    order = lambda k: sha256(k.encode()).digest()
    return sorted(changed + sorted(clear, key=order)[:3] + sorted(controls, key=order)[:2],
                  key=order)


def build():
    paths = {}
    for batch, source in SOURCES.items():
        for line in Path(source+'_validation.sha256').read_text().splitlines():
            digest, path = line.split()
            paths[batch+'/'+Path(path).name] = digest, Path(path)
    images = []
    names = packet(read(ROOT/'repeat-01.json')['rows'])
    for key in names:
        digest, path = paths[key]
        data = path.read_bytes()
        if sha256(data).hexdigest() != digest:
            raise ValueError('Changed image')
        images.append('data:image/jpeg;base64,' + base64.b64encode(data).decode())
    return Path('blind_review.html').read_text().replace('PHOTO_DATA', json.dumps(images))


if __name__ == '__main__':
    page = build()
    with Path(sys.argv[1]).open('x') as f:
        f.write(page)
