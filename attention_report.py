"""Local study report. Keep previous creator review and predictions untouched."""
from html import escape
from pathlib import Path
import sys

from attention_gallery import SCRIPT, card, controls
from attention_score import read, summarize


def table(rows):
    if not rows:
        return '<p>No eligible choices.</p>'
    methods = dict(gemma='Gemma',deepgaze='DeepGaze III',foreground='Foreground',
                   majority='Two of three',unanimous='All three',apple='Apple attention',
                   apple_majority='Two of three with Apple replacing DeepGaze',center='Image center')
    if 'mutual' in next(iter(rows.values()))['support']:
        methods = {'mutual':'Two-way boxes', **methods}
    data = summarize(rows,'support')
    yes = sum(r['supported'] for r in rows.values())
    total = len(rows)
    lines = ['<div style="overflow:auto"><table style="text-align:left;border-spacing:14px 8px">',
             '<tr><th>Check</th><th>Supported kept</th><th>Unsupported left</th><th>Supported share</th></tr>']
    for key,label in [('base','Locked choices'), *methods.items()]:
        kept,left = (yes,total-yes) if key=='base' else (
            len(data[key]['kept']),len(data[key]['remaining']))
        share = f'{kept/(kept+left):.1%}' if kept+left else '—'
        lines.append(f'<tr><th>{label}</th><td>{kept} / {yes}</td><td>{left} / {total-yes}</td><td>{share}</td></tr>')
    return ''.join(lines)+'</table></div>'


def report(folder):
    d = read(folder/'results.json')
    nested = (folder/'nested.json').exists()
    if nested:
        audit = read(folder/'nested.json')
        for group, results in audit['groups'].items():
            for n,record in results['cases'].items():
                d[group]['cases'][n]['support']['mutual'] = record['flags']['mutual']
    html = controls()
    html.append(f"""</nav><h2>Spatial support across {d['photos']} photos</h2>
    <p>Gemma is the primary check. The vote on each card is a separate comparison.
    {len(d['targets'])} marked vertical targets, {len(d['abstained'])} original abstentions
    and {len(d['filtered'])} lines already withheld by the area check.</p>""")
    if nested:
        html[-1] = html[-1].replace('Gemma is the primary check.',
                                    'The two-way check requires each box to contain the other center.')
        html.append('<p><a href="nested.json">Two-way results and separate abstention audit</a></p>')
    if 'hashes' not in d:
        html.append('<p>Retrospective transfer check. These earlier batches contributed to area calibration.</p>')
    for group,title in [('rows','Vertical lines'),('non_line_controls','Other subject choices')]:
        rows = d[group]['cases']
        html.extend([f'<h2>{title}</h2>', table(rows)])
        for label in sorted({r['primary']['label'] for r in rows.values()}):
            subset = {n:r for n,r in rows.items() if r['primary']['label']==label}
            html.append(f'<details><summary>Predicted {escape(label)} · {len(subset)}</summary>{table(subset)}</details>')
        html.append('<div class="grid">')
        for n,r in rows.items():
            caption = 'Gemma keeps' if r['support']['gemma'] else 'Gemma withholds'
            if nested:
                caption += ' · Two-way keeps' if r['support']['mutual'] else ' · Two-way withholds'
            html.append('<section>'+card(folder,n,r,group)+f'<small>{caption}</small></section>')
        html.append('</div>')
    html.append(SCRIPT)
    return ''.join(html)


if __name__ == '__main__':
    folder = Path(sys.argv[1])
    html = report(folder)
    with (folder/'index.html').open('x') as f:
        f.write(html)
