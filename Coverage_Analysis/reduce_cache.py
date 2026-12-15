#!/usr/bin/env python3
"""
Shrink the per-operator H3 coverage caches so they fit in a GitHub repo.

The analysis caches each operator's covered area as a sorted array of unique
H3 *res-9* cells (cache/<Op>_<N>.npy, ~330-445 MB each). This downsamples those
to a coarser H3 resolution (default res-7) by replacing each res-9 cell with its
parent and de-duplicating, which cuts the count ~7x per level (res-7 is ~49x
smaller) and brings each file well under GitHub's 100 MB/file limit.

  python3 reduce_cache.py                 # res-9 cache/ -> res-7 cache_reduced/
  python3 reduce_cache.py --res 8         # finer (bigger files, closer numbers)

Trade-off: operator *total* footprints and the SU-PWS *union* reproduce closely,
but exclusive/pairwise overlap percentages are computed at res-9 in the paper, so
a coarser grid shifts them slightly (more at res-7 than res-8). Use this only for
the lightweight in-repo reproduction; Option A/B give the exact numbers.

Standard library + numpy only.
"""
import argparse
import glob
import os

import numpy as np


def parent_vec(h, p):
    """Vectorised H3 parent at resolution p (same bit layout as conus_coverage.py)."""
    tail = np.uint64(sum(7 << (3 * (15 - r)) for r in range(p + 1, 16)))
    res_mask = np.uint64(0xF) << np.uint64(52)
    return (h & ~res_mask) | (np.uint64(p) << np.uint64(52)) | tail


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", default="cache", help="folder with res-9 <Op>_<N>.npy caches")
    ap.add_argument("--out", default="cache_reduced", help="folder for the reduced caches")
    ap.add_argument("--res", type=int, default=7, help="target H3 resolution (7 or 8)")
    a = ap.parse_args()

    os.makedirs(a.out, exist_ok=True)
    caches = sorted(glob.glob(os.path.join(a.cache, "*.npy")))
    if not caches:
        raise SystemExit(f"no .npy caches in {a.cache}/ -- build them first by running "
                         "conus_coverage.py (or run_coverage.py) once on the FCC data.")

    print(f"reducing {len(caches)} cache(s) to res-{a.res}:")
    for src in caches:
        cells = np.load(src, mmap_mode="r")
        reduced = np.unique(parent_vec(np.asarray(cells, dtype=np.uint64), a.res))
        base = os.path.basename(src)[:-4]                 # strip .npy
        dst = os.path.join(a.out, f"{base}_res{a.res}.npy")
        np.save(dst, reduced)
        sm, dm = os.path.getsize(src) / 1e6, os.path.getsize(dst) / 1e6
        print(f"  {base}: {len(cells):,} res-9 -> {len(reduced):,} res-{a.res} cells   "
              f"{sm:.0f} MB -> {dm:.1f} MB")
    print(f"\nwrote reduced caches to {a.out}/  (commit these for the lightweight path)")


if __name__ == "__main__":
    main()
