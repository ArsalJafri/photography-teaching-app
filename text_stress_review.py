"""Local subject-level comparison with independent context and geometry panels."""
from html import escape
from pathlib import Path
import sys

from text_review import HEADER, TOGGLES, VIEWS, card, photo
from text_stress import read


def subject_table(report):
    body = []
    for name,row in report.items():
        for subject in row['native']:
            values = []
            for method in ('native','confirmed','context'):
                item = row[method][subject]
                values.append('<strong>Exact</strong>' if item['exact'] else
                              '<em>Located</em>' if item['located'] else '—')
            body.append(f'<tr><td>{escape(name)} · {escape(subject)}</td>'+
                        ''.join(f'<td>{v}</td>' for v in values)+'</tr>')
    return ('<table style="max-width:800px"><thead><tr><th>Subject</th><th>Native</th>'
            '<th>Confirmed</th><th>After context</th></tr></thead><tbody>'+
            ''.join(body)+'</tbody></table>')


def render(root):
    folder = 'text-stress-01'
    report = read(root/folder/'subjects.json')
    data = read(root/folder/'compare.json')
    repeat = report.pop('no6')
    html = HEADER+"""
    <style>td,th{width:25%}td{border-bottom:1px solid #414642}article td,article th{width:33%}</style>
    <h2>Neighboring signs</h2>
    <p>Each row represents one physical sign marked before testing. Exact means at least one
    marked line was read correctly. Located means the position matched but the reading differed.
    A dash means no marked line matched. Unassigned lines get no credit.</p>"""
    html += subject_table(report)+'<h3>Repeated sign design · scored separately</h3>'
    html += subject_table({'no6':repeat})
    html += ('<h2>Before context</h2><p>Open a photo for the gray view. Controls have no marked signs. '
             'Boxes trace lettering.</p>'+TOGGLES+'<section>')
    html += ''.join(photo(k,r,folder) for k,r in data.items())+'</section>'
    html += '<p>Open individual votes in order. '+' · '.join(VIEWS)+'. Only four sign votes pass.</p>'
    for source,prefix,title in [(folder+'/context','auto','Frozen proposals'),
                                (folder+'/context','probe','Manual controls · outside the score'),
                                ('text-geometry-01','geometry','Location only · exploratory across batches')]:
        rows = read(root/source/'review.json')
        html += f'<h2>{title}</h2>'
        if prefix=='probe':
            html += ('<p>The glass crop includes real signs near its center. '
                     'Treat this manual control as ambiguous. The frame has no clear lettering.</p>')
        html += '<section class="cards">'
        html += ''.join(card(source,k,r) for k,r in rows.items() if k.startswith(prefix+'-'))
        html += '</section>'
    return html+'</body></html>'


if __name__=='__main__':
    with Path(sys.argv[1]).open('x') as f:
        f.write(render(Path('results')))
