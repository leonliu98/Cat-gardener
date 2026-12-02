"""Multiprocess cached-segmentation generator for all breeds and outfits."""
import os
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(__file__))
from generate_cats import BREEDS, action_pack_scale, apply_breed_and_outfit, clean_base_sprite, pack_cat_sprite
import generate_cats as gc


def _process_one_frame(task):
    base_dir, out_dir, act, fn = task
    raw_im = Image.open(os.path.join(base_dir, act, fn)).convert("RGBA")
    im = clean_base_sprite(raw_im, act, fn)
    arr = np.array(im, dtype=np.float32)
    orig_seg = gc.segment_sprite
    seg = orig_seg(arr)

    def _return_cached(_a, s=seg):
        return s

    gc.segment_sprite = _return_cached
    sc = action_pack_scale(act)
    count = 0
    try:
        for breed in BREEDS:
            for outfit_key, xmas in (("normal", False), ("xmas", True)):
                dst_act = os.path.join(out_dir, breed, outfit_key, act)
                os.makedirs(dst_act, exist_ok=True)
                dst_path = os.path.join(dst_act, fn)
                if breed == "black" and not xmas:
                    out_im = im
                else:
                    out_im = apply_breed_and_outfit(im, breed, xmas, act)
                pack_cat_sprite(out_im, sc).save(dst_path, optimize=True)
                count += 1
    finally:
        gc.segment_sprite = orig_seg
    return count


def fast_generate_all(base_dir: str, out_dir: str, only_actions=None):
    actions = [d for d in sorted(os.listdir(base_dir)) if os.path.isdir(os.path.join(base_dir, d))]
    if only_actions is not None:
        actions = [a for a in actions if a in only_actions]
    tasks = []
    for act in actions:
        src_act = os.path.join(base_dir, act)
        for fn in sorted(os.listdir(src_act)):
            if fn.lower().endswith(".png"):
                tasks.append((base_dir, out_dir, act, fn))

    total = 0
    workers = min(12, max(1, (os.cpu_count() or 4) - 2))
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futs = [pool.submit(_process_one_frame, t) for t in tasks]
        for f in as_completed(futs):
            total += f.result()
    print(f"Fast-generated {total} compact defringed frames across {len(tasks)} source frames!")


if __name__ == "__main__":
    proj = r"d:\Antigravity\window-gardener"
    fast_generate_all(os.path.join(proj, "assets", "base_cat"), os.path.join(proj, "assets", "cats"))
