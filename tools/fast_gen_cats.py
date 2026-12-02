"""Fast cached-segmentation generator for all breeds and outfits."""
import os
import sys
from PIL import Image

sys.path.insert(0, os.path.dirname(__file__))
from generate_cats import BREEDS, segment_sprite, apply_breed_and_outfit
import generate_cats as gc


def fast_generate_all(base_dir: str, out_dir: str):
    actions = [d for d in sorted(os.listdir(base_dir)) if os.path.isdir(os.path.join(base_dir, d))]
    seg_cache = {}
    orig_seg = gc.segment_sprite

    def cached_seg(arr):
        key = (arr.shape[0], arr.shape[1], int(arr[::16, ::16, 3].sum()))
        # Use explicit per-frame key set below
        return orig_seg(arr)

    total = 0
    for act in actions:
        src_act = os.path.join(base_dir, act)
        for fn in sorted(os.listdir(src_act)):
            if not fn.lower().endswith(".png"):
                continue
            im = Image.open(os.path.join(src_act, fn)).convert("RGBA")
            import numpy as np
            arr = np.array(im, dtype=np.float32)
            seg = orig_seg(arr)

            def _return_cached(_a, s=seg):
                return s

            gc.segment_sprite = _return_cached
            for breed in BREEDS:
                for outfit_key, xmas in (("normal", False), ("xmas", True)):
                    dst_act = os.path.join(out_dir, breed, outfit_key, act)
                    os.makedirs(dst_act, exist_ok=True)
                    dst_path = os.path.join(dst_act, fn)
                    if os.path.isfile(dst_path) and os.path.getsize(dst_path) > 100 and act != "hiss":
                        continue
                    if breed == "black" and not xmas:
                        im.save(dst_path)
                    else:
                        apply_breed_and_outfit(im, breed, xmas, act).save(dst_path)
                    total += 1
    gc.segment_sprite = orig_seg
    print(f"Fast-generated {total} frames!")


if __name__ == "__main__":
    proj = r"d:\Antigravity\window-gardener"
    fast_generate_all(os.path.join(proj, "assets", "base_cat"), os.path.join(proj, "assets", "cats"))
