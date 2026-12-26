"""Retrospective line-only comparison. Never add feedback or change detail scoring."""
import json
from pathlib import Path
import sys

from paired_feedback import BATCHES, ROOT, VIEWS, compatible, grade, read, reference, select, tracks


def area(p):
    l, t, r, b = p['box']
    return (r-l)*(b-t)


def evidence(data):
    pick = select(data, 'stable')
    if not pick['line']:
        return None
    options = {v: [p for p in data[v] if p['label'] == pick['label']] for v in VIEWS}
    paths = tracks(options)
    conflict = any(not compatible(a, b) for i,a in enumerate(paths) for b in paths[:i])
    top = [(1, data[v][0]) for v in VIEWS]
    rivals = [path for path in paths if not compatible(top, path)]
    shares = []
    for i, (_, p) in enumerate(top):
        size = area(p)
        rival = max((area(path[i][1]) for path in rivals), default=0)
        shares.append(size/(size+rival) if size+rival else 0)
    return dict(label=pick['label'], line=pick['line'], conflict=conflict, share=min(shares))


def assess(data, ref):
    info = evidence(data)
    if info:
        info['supported'] = grade(select(data, 'stable'), ref)['line_hit']
    return info


def summarize(rows, field='supported'):
    eligible = {n:r for n,r in rows.items() if r.get(field) is not None}
    def counts(kept):
        return dict(supported=[n for n in kept if eligible[n][field]],
                    unsupported=[n for n in kept if not eligible[n][field]])
    ranked = sorted(eligible, key=lambda n: -eligible[n]['share'])
    curve = {str(i):counts(ranked[:i]) for i in range(1,len(ranked)+1)
             if i == len(ranked) or eligible[ranked[i-1]]['share'] != eligible[ranked[i]]['share']}
    return dict(original=counts(eligible),
                filtered=counts([n for n in eligible if not eligible[n]['conflict']]),
                ranked=curve)


def study():
    rows = {}
    repeat = read(ROOT/'repeat-01.json')['rows']
    user = read(ROOT/'review-answers-01.json')
    for batch, (scores, folder) in BATCHES.items():
        for name, sample in read(ROOT/scores).items():
            key = batch+'/'+name
            info = assess(read(ROOT/folder/(name+'.json')), sample['reference'])
            if (info and info['line']) != sample['stable']['line']:
                raise ValueError('Line mismatch for '+key)
            if info:
                if info['supported'] != sample['stable']['line_hit']:
                    raise ValueError('Grade mismatch for '+key)
                info.update(repeat=repeat[key]['repeat_hit'], user=user.get(key, {}).get('supported'))
                rows[key] = info
    for n, label in read(Path('subject_paired.json')).items():
        info = assess(read(ROOT/'paired-validation-01/r18'/(n+'.json')), reference(label))
        if info:
            rows['independent/'+n] = info
    return dict(rows=rows, original=summarize(rows), repeat=summarize(rows,'repeat'),
                user=summarize(rows,'user'))


if __name__ == '__main__':
    result = study()
    with Path(sys.argv[1]).open('x') as output:
        json.dump(result, output, indent=2)
        output.write('\n')
