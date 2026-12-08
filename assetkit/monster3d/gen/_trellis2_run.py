"""Runs inside TRELLIS.2's venv (not importable from assetkit): argv = repo weights dino image.png out.glb seed pipeline_type.

weights is a local copy of microsoft/TRELLIS.2-4B; dino is a local copy of the DINOv3 ViT-L/16 image encoder that its
pipeline.json names (facebook/dinov3-vitl16-pretrain-lvd1689m is gated, so it is fetched once by the user and passed
as a path). The input is RGBA, so the gated background-removal model is never needed and is stubbed out. Writes the
shape only (vertices and triangles, z up) as a .glb; textures are not baked.
"""
import json
import os
import sys

repo, weights, dino, img, out, seed, ptype = sys.argv[1:8]
sys.path.insert(0, repo)
os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"
os.environ.setdefault("ATTN_BACKEND", "sdpa")   # no flash-attn or xformers wheel on Windows: dense attention is torch sdpa,
os.environ["SPARSE_ATTN_BACKEND"] = "xformers"  # sparse (variable-length) attention goes through the stand-in below
cfg = os.path.join(weights, "pipeline.json")
j = json.load(open(cfg))
j["args"]["image_cond_model"]["args"]["model_name"] = dino.replace("\\", "/")
local = os.path.join(weights, "pipeline.local.json")
json.dump(j, open(local, "w"))
import numpy as np  # noqa: E402
import torch  # noqa: E402
import trimesh  # noqa: E402
from PIL import Image  # noqa: E402
from trellis2.pipelines import rembg  # noqa: E402
from trellis2.pipelines import Trellis2ImageTo3DPipeline  # noqa: E402

rembg.BiRefNet = lambda **kw: None


class _Xops:  # the only two xformers calls the sparse attention makes, as a per-sequence torch sdpa loop
    class fmha:
        class BlockDiagonalMask:
            @staticmethod
            def from_seqlens(q, kv):
                return list(zip(q, kv))

    @staticmethod
    def memory_efficient_attention(q, k, v, mask):
        outs, a, b = [], 0, 0
        for lq, lk in mask:
            qq, kk, vv = (t[0, x:x + n].transpose(0, 1)[None] for t, x, n in ((q, a, lq), (k, b, lk), (v, b, lk)))
            outs.append(torch.nn.functional.scaled_dot_product_attention(qq, kk, vv)[0].transpose(0, 1))
            a, b = a + lq, b + lk
        return torch.cat(outs, 0)[None]


sys.modules["xformers"] = type(sys)("xformers")
sys.modules["xformers.ops"] = sys.modules["xformers"].ops = _Xops   # `import xformers.ops as xops` finds it
pipe = Trellis2ImageTo3DPipeline.from_pretrained(weights, config_file="pipeline.local.json")
pipe.cuda()
mesh = pipe.run(Image.open(img), seed=int(seed), pipeline_type=ptype)[0]
v = mesh.vertices.detach().float().cpu().numpy()
f = mesh.faces.detach().cpu().numpy().astype(np.int64)
trimesh.Trimesh(v, f, process=False).export(out)
print("TRELLIS2", out, len(v), "vertices", len(f), "triangles", ptype)
