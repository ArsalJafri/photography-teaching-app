"""Offline DeepGaze III next fixation after one simulated central fixation."""
from hashlib import sha256
from math import log
from pathlib import Path
import sys
from types import ModuleType
from unittest.mock import patch

import numpy as np
from PIL import Image
import torch
from torchvision.models import densenet201

WEIGHTS = '20b6dead18ce18f0117aff7e48c68737d5226935455e3844ae7f22216fd1a422'


def load(folder):
    checkpoint = folder/'deepgaze3.pth'
    if sha256(checkpoint.read_bytes()).hexdigest() != WEIGHTS:
        raise ValueError('Unexpected DeepGaze weights')
    # Import only III. The package initializer also imports unrelated CLIP models.
    package = ModuleType('deepgaze_pytorch')
    package.__path__ = [str(folder/'deepgaze_pytorch')]
    sys.modules[package.__name__] = package
    from deepgaze_pytorch.deepgaze3 import DeepGazeIII
    # The full checkpoint includes DenseNet. Avoid the constructor's network fetch.
    with patch.object(torch.hub, 'load', return_value=densenet201(weights=None)):
        model = DeepGazeIII(pretrained=False)
    model.load_state_dict(torch.load(checkpoint,map_location='cpu',weights_only=True),strict=True)
    return model.eval()


@torch.inference_mode()
def predict(model, path):
    with Image.open(path) as image:
        w,h = image.size
        rgb = torch.from_numpy(np.array(image)).permute(2,0,1).float()[None]
    bias = torch.full((1,h,w),-log(h*w))
    def history(size):
        return torch.tensor([[(size-1)/2, np.nan, np.nan, np.nan]])
    density = model(rgb,bias,history(w),history(h)).reshape(h,w).exp().numpy()
    if not np.isclose(density.sum(),1,atol=1e-4):
        raise ValueError(path)
    return density


if __name__ == '__main__':
    torch.set_num_threads(4)
    model = load(Path('fixtures/semantic-models/gaze'))
    root = Path(sys.argv[1])
    out = root/'deepgaze'
    out.mkdir(exist_ok=True)
    for path in sorted((root/'gray').glob('*.png')):
        target = out/(path.stem+'.npy')
        if not target.exists():
            density = predict(model,path)
            with target.open('xb') as f:
                np.save(f,density)
