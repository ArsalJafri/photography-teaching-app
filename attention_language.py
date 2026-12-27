"""Loopback only. Use the installed Gemma vision model on clean grayscale images."""
import base64, json, sys
from pathlib import Path
from urllib.request import Request, build_opener, ProxyHandler

PROMPT = """Identify the single main photographic subject. Consider what the photographer emphasizes, including how objects interact. Ignore incidental objects. If there are multiple equally important subjects, a group, or no dominant object, use label none and zeros. Otherwise use a singular English noun and a tight box around the entire visible subject. Output only JSON with label and box_2d in [ymin,xmin,ymax,xmax] coordinates scaled 0 to 1000."""
SCHEMA = dict(type='object', properties=dict(label=dict(type='string'),
              box_2d=dict(type='array',items=dict(type='integer'),minItems=4,maxItems=4)),
              required=['label','box_2d'],additionalProperties=False)


def predict(path, prompt=PROMPT, schema=SCHEMA, *, max_tokens=128, timeout=180):
    uri = 'data:image/png;base64,' + base64.b64encode(path.read_bytes()).decode()
    content = [dict(type='text',text=prompt),dict(type='image_url',image_url=dict(url=uri))]
    payload = dict(model='photo-local',messages=[dict(role='user',content=content)],
                   temperature=0,max_tokens=max_tokens,response_format=dict(type='json_schema',
                   json_schema=dict(name='subject',strict=True,schema=schema)))
    req = Request('http://127.0.0.1:12547/v1/chat/completions',
                  json.dumps(payload).encode(), {'Content-Type':'application/json'})
    with build_opener(ProxyHandler({})).open(req, timeout=timeout) as response:
        return json.load(response)


if __name__ == '__main__':
    root = Path(sys.argv[1])
    out = root/'gemma'
    out.mkdir(exist_ok=True)
    for path in sorted((root/'gray').glob('*.png')):
        target = out/(path.stem+'.json')
        if target.exists():
            continue
        response = predict(path)
        with target.open('x') as f:
            json.dump(response, f, indent=2)
        print(path.stem, response['choices'][0]['message']['content'], flush=True)
