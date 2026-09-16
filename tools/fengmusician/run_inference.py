# -*- coding: utf-8 -*-
import sys, os, random, time
sys.path.insert(0, r"~/FengMedia/fengmusician/notagen/NotaGen/gradio")
os.chdir(r"~/FengMedia/fengmusician/notagen/NotaGen/gradio")

SEED = 20260911
random.seed(SEED)
import numpy as np
np.random.seed(SEED)
import torch
torch.manual_seed(SEED)
torch.cuda.manual_seed_all(SEED)

import inference  # loads model onto GPU

t0 = time.time()
abc = inference.inference_patch('Classical', 'Mozart, Wolfgang Amadeus', 'Keyboard')
el = time.time() - t0

out = r"~/FengMedia/fengmusician/output/notagen/notagen_piece.abc"
with open(out, 'w', encoding='utf-8') as f:
    f.write(abc)
print("\nDONE in %.1fs, wrote %s (%d bytes)" % (el, out, os.path.getsize(out)))
