"""Local detector comparison. All images and responses stay in the experiment."""
import json
from pathlib import Path
import sys

from PIL import Image, ImageOps

from subject_study import recolor, variants
from vision_study import gray

FOLDERS = {'validation': 'subject-validation-01', 'overlap': 'subject-validation-01',
           'fresh': 'face-validation-01', 'semantic': 'semantic-01'}


def sources(split):
    if split == 'diagnostics':
        return {n: Path('results/reel-review/inputs') / n for n in ('05.png','18.png','22.png')}
    labels = json.loads(Path(f'subject_{split}.json').read_text())
    return {n: Path('fixtures', FOLDERS[split], n) for n in labels}


PROMPT = ('person. boat. car. train. airplane. bicycle. horse. cow. bird. dog. cat. '
          'tree. sign. statue. hut. building. tower. sphere. umbrella. bench.')


def grounding_detector(folder, prompt=PROMPT):
    import torch
    from transformers import AutoProcessor, AutoModelForZeroShotObjectDetection
    proc = AutoProcessor.from_pretrained(folder, local_files_only=True, use_fast=False)
    model = AutoModelForZeroShotObjectDetection.from_pretrained(
        folder, local_files_only=True, use_safetensors=True).eval()

    @torch.inference_mode()
    def detect(im):
        batch = proc(images=im, text=prompt, return_tensors='pt')
        raw = proc.post_process_grounded_object_detection(
            model(**batch), batch.input_ids, threshold=.2, text_threshold=.2)[0]
        return [{'label': label, 'score': s.item(), 'box': b.tolist()}
                for label, s, b in zip(raw['text_labels'], raw['scores'], raw['boxes'], strict=True)]
    return detect


def load_detector(folder):
    import torch
    from transformers import AutoImageProcessor, AutoModelForObjectDetection
    torch.set_num_threads(6)
    if folder.name == 'dino':
        return grounding_detector(folder)
    proc = AutoImageProcessor.from_pretrained(folder, use_fast=False, local_files_only=True)
    model = AutoModelForObjectDetection.from_pretrained(folder, local_files_only=True,
                                                        use_safetensors=True).eval()

    @torch.inference_mode()
    def detect(im):
        result = model(**proc(images=im, return_tensors='pt'))
        raw = proc.post_process_object_detection(result, threshold=.2)[0]
        return [{'label': model.config.id2label[i.item()], 'score': s.item(), 'box': b.tolist()}
                for i, s, b in zip(raw['labels'], raw['scores'], raw['boxes'], strict=True)]
    return detect


def views(im):
    yield 'rgb', im
    mono = gray(im)
    yield 'gray', mono
    yield from variants(mono)
    yield 'mirror', ImageOps.mirror(mono)
    yield 'recolor', recolor(im)


def infer(detect, images, out):
    out.mkdir(parents=True, exist_ok=False)
    for name, source in images.items():
        data = {}
        for kind, image in views(Image.open(source).convert('RGB')):
            props = detect(image)
            for prop in props:
                l, t, r, b = [min(1., max(0., x)) for x in prop['box']]
                prop['box'] = [1-r, t, 1-l, b] if kind == 'mirror' else [l, t, r, b]
            data[kind] = sorted(props, key=lambda p: -p['score'])
        (out / (name + '.json')).write_text(json.dumps(data, indent=2)+'\n')
        print(name, [(p['label'], round(p['score'], 2)) for p in data['gray'][:3]], flush=True)


if __name__ == '__main__':
    model, output, *splits = sys.argv[1:]
    detect = load_detector(Path('fixtures/semantic-models', model))
    Path(output).mkdir(parents=True, exist_ok=False)
    for split in splits:
        infer(detect, sources(split), Path(output) / split)
