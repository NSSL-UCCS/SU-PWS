#!/usr/bin/env python3
"""
Download the FCC BDC 4G LTE hexagon GeoPackages (as of June 30, 2025) for
Verizon, AT&T and T-Mobile, as listed in fcc_manifest.csv (152 files, ~12.3 GB).

  python3 fetch_fcc_data.py                 # -> ./fcc_data/{verizon,att,tmobile}/
  python3 fetch_fcc_data.py --reuse ~/Downloads   # first move files already downloaded

* Standard library only. Resumable: re-run it and it skips files already complete
  (exact byte size from the manifest), and retries anything missing or truncated.
* Same endpoint the FCC site's "Hexagon Coverage - GeoPackage" button uses.
"""
import argparse, csv, os, shutil, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor

URL = "https://broadbandmap.fcc.gov/nbm/map/api/getNBMDataDownloadFile/{id}/2"
HDR = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36",
       "Referer": "https://broadbandmap.fcc.gov/data-download/data-by-provider?version=jun2025&pubDataVer=jun2025",
       "Accept": "*/*"}
HERE = os.path.dirname(os.path.abspath(__file__))


def fetch(row, out):
    dst = os.path.join(out, row["op"], row["file"]); size = int(row["bytes"])
    if os.path.exists(dst) and os.path.getsize(dst) == size:
        return "skip", row["file"]
    tmp = dst + ".part"
    for attempt in range(1, 5):
        try:
            req = urllib.request.Request(URL.format(id=row["id"]), headers=HDR)
            with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "wb") as f:
                shutil.copyfileobj(r, f, 1 << 20)
            got = os.path.getsize(tmp)
            if got != size:
                raise IOError(f"got {got} bytes, expected {size}")
            os.replace(tmp, dst)
            return "ok", row["file"]
        except Exception as e:
            err = e; time.sleep(5 * attempt)
    return "FAIL", f"{row['file']}: {err}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default=os.path.join(HERE, "fcc_manifest.csv"))
    ap.add_argument("--out", default=os.path.join(HERE, "fcc_data"))
    ap.add_argument("--reuse", help="folder with already-downloaded files to move in (e.g. ~/Downloads)")
    ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args()
    rows = list(csv.DictReader(open(a.manifest)))
    for op in {r["op"] for r in rows}:
        os.makedirs(os.path.join(a.out, op), exist_ok=True)
    if a.reuse:
        src = os.path.expanduser(a.reuse); moved = 0
        for r in rows:
            p = os.path.join(src, r["file"]); dst = os.path.join(a.out, r["op"], r["file"])
            if os.path.exists(p) and os.path.getsize(p) == int(r["bytes"]) and not os.path.exists(dst):
                shutil.move(p, dst); moved += 1
        print(f"moved {moved} complete files from {src}")
    todo = [r for r in rows if not (os.path.exists(p := os.path.join(a.out, r["op"], r["file"]))
                                    and os.path.getsize(p) == int(r["bytes"]))]
    gb = sum(int(r["bytes"]) for r in todo) / 1e9
    print(f"{len(rows) - len(todo)} of {len(rows)} already complete; downloading {len(todo)} ({gb:.2f} GB)")
    fails = []
    with ThreadPoolExecutor(a.workers) as ex:
        for i, (st, msg) in enumerate(ex.map(lambda r: fetch(r, a.out), sorted(todo, key=lambda r: int(r["bytes"]))), 1):
            print(f"[{i}/{len(todo)}] {st} {msg}", flush=True)
            if st == "FAIL":
                fails.append(msg)
    if fails:
        print(f"\n{len(fails)} failed -- just re-run this script:\n  " + "\n  ".join(fails)); sys.exit(1)
    print(f"\nAll {len(rows)} files complete in {a.out}")


if __name__ == "__main__":
    main()
