"""Exploratory independent scene descriptions. No edits to existing labels or scores."""
import json
from pathlib import Path
import sys

from attention_language import predict
from attention_reciprocal import support
from attention_score import read, summarize

ROLES = ['single', 'relationship', 'group', 'scene']
PROMPT = """What carries the visual emphasis in this photograph? Decide from the entire image.
Choose single only if one individual person, animal or object is clearly dominant on its own.
Choose relationship if two different subjects or a subject and its environment jointly carry the picture.
Choose group for several similar subjects without one dominant individual.
Choose scene for a vista, pattern, or no distinct focal subject.
Respond with JSON containing role and a brief noun phrase for the focus. Do not identify people by name."""
SCHEMA = dict(type='object', properties=dict(role=dict(type='string',enum=ROLES),
              focus=dict(type='string')),required=['role','focus'],additionalProperties=False)


def audit(group, folder):
    rows = {}
    for name, original in group.items():
        response = read(folder/(name+'.json'))['choices'][0]
        if response['finish_reason'] != 'stop':
            raise ValueError(name)
        vote = json.loads(response['message']['content'])
        if vote['role'] not in ROLES:
            raise ValueError(name)
        boxes = support(original['primary']['box'],original['language'].get('box'))
        single = vote['role']=='single'
        rows[name] = dict(supported=original['supported'], vote=vote,
                          rules=dict(mutual=boxes['mutual'], single=single,
                                     combined=single and boxes['mutual']))
    return dict(cases=rows, summary=summarize(rows,'rules'))


if __name__ == '__main__':
    command, src, dst = sys.argv[1:]
    source, folder = Path(src),Path(dst)
    data = read(source/'results.json')
    groups = {k:data[k]['cases'] for k in ('rows','non_line_controls')}
    if command == 'infer':
        folder.mkdir(parents=True)
        for name in sorted(set().union(*groups.values())):
            response = predict(source/'gray'/(name+'.png'), PROMPT, SCHEMA)
            with (folder/(name+'.json')).open('x') as out:
                json.dump(response,out,indent=2)
    elif command == 'score':
        result = {k:audit(v,folder) for k,v in groups.items()}
        with (folder/'results.json').open('x') as out:
            json.dump(result,out,indent=2)
    else:
        raise ValueError(command)
