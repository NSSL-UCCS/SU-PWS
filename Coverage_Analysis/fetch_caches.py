#!/usr/bin/env python3
"""
Download the pre-built per-operator H3 coverage caches from Zenodo into cache/,
so you can reproduce the coverage results without the 12.3 GB raw FCC download
(README Option B).

  python3 fetch_caches.py                 # -> ./cache/{Verizon_51,ATT_51,TMobile_50}.npy
  python3 fetch_caches.py --out cache     # same (explicit target folder)
  python3 fetch_caches.py --list          # just list the record's files, download nothing

Zenodo record: https://doi.org/10.5281/zenodo.25216958  (record 25216958)

* Standard library only. Resumable: re-run it and it skips files already present
  with the right size, and retries anything missing or truncated.
* Verifies each file against the MD5 checksum published in the Zenodo record.
"""
import argparse, hashlib, json, os, sys, time, urllib.request

RECORD_ID = "25216958"
API = f"https://zenodo.org/api/records/{RECORD_ID}"
# Fallback if the API can't be parsed: the three files this record holds and the
# public per-file download URL pattern. Sizes/checksums unknown in this path.
EXPECTED = ["Verizon_51.npy", "ATT_51.npy", "TMobile_50.npy"]
DL = f"https://zenodo.org/records/{RECORD_ID}/files/{{key}}?download=1"
HDR = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) fetch_caches.py"}
HERE = os.path.dirname(os.path.abspath(__file__))


def list_files():
    """Return [(name, size_or_None, md5_or_None, url)] from the Zenodo API, or a
    hardcoded fallback if the API is unreachable/unparseable."""
    try:
        req = urllib.request.Request(API, headers=HDR)
        with urllib.request.urlopen(req, timeout=60) as r:
            data = json.load(r)
        out = []
        for f in data.get("files", []):
            key = f.get("key")
            size = f.get("size")
            chk = (f.get("checksum") or "")
            md5 = chk.split(":", 1)[1] if chk.startswith("md5:") else None
            url = (f.get("links", {}) or {}).get("self") or DL.format(key=key)
            out.append((key, size, md5, url))
        if out:
            return out
    except Exception as e:
        print(f"(could not read Zenodo API: {e}; using fallback file list)")
    return [(k, None, None, DL.format(key=k)) for k in EXPECTED]


def md5sum(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def ok(path, size, md5):
    """True if path already exists and matches the known size/checksum."""
    if not os.path.exists(path):
        return False
    if size is not None and os.path.getsize(path) != size:
        return False
    if md5 is not None and md5sum(path) != md5:
        return False
    return True


def _mmss(s):
    s = int(max(s, 0))
    return f"{s // 60:02d}:{s % 60:02d}"


def _progress(name, done, total, elapsed):
    spd = done / elapsed if elapsed > 0 else 0          # bytes/s
    if total:
        pct = done / total * 100
        fill = int(pct // 5)
        bar = "#" * fill + "-" * (20 - fill)
        eta = (total - done) / spd if spd > 0 else 0
        sys.stdout.write(f"\r  {name:16} [{bar}] {pct:5.1f}%  "
                         f"{done/1e6:6.0f}/{total/1e6:.0f} MB  {spd/1e6:4.1f} MB/s  ETA {_mmss(eta)}   ")
    else:
        sys.stdout.write(f"\r  {name:16} {done/1e6:6.0f} MB  {spd/1e6:4.1f} MB/s   ")
    sys.stdout.flush()


def fetch(name, size, md5, url, out):
    dst = os.path.join(out, name)
    if ok(dst, size, md5):
        return "skip", name
    tmp = dst + ".part"
    for attempt in range(1, 5):
        try:
            req = urllib.request.Request(url, headers=HDR)
            with urllib.request.urlopen(req, timeout=300) as r, open(tmp, "wb") as f:
                total = size or int(r.headers.get("Content-Length") or 0)
                done, t0, last = 0, time.time(), 0.0
                while True:
                    chunk = r.read(1 << 20)
                    if not chunk:
                        break
                    f.write(chunk)
                    done += len(chunk)
                    now = time.time()
                    if now - last > 0.25:
                        _progress(name, done, total, now - t0)
                        last = now
                _progress(name, done, total, time.time() - t0)
                sys.stdout.write("\n")
            got = os.path.getsize(tmp)
            if size is not None and got != size:
                raise IOError(f"got {got} bytes, expected {size}")
            if md5 is not None and md5sum(tmp) != md5:
                raise IOError("MD5 mismatch")
            os.replace(tmp, dst)
            return "ok", name
        except Exception as e:
            err = e
            time.sleep(5 * attempt)
    return "FAIL", f"{name}: {err}"


def main():
    ap = argparse.ArgumentParser(description="Fetch coverage caches from Zenodo into cache/.")
    ap.add_argument("--out", default=os.path.join(HERE, "cache"),
                    help="target folder (default: ./cache)")
    ap.add_argument("--list", action="store_true", help="list the record's files and exit")
    a = ap.parse_args()

    files = list_files()
    if a.list:
        print(f"Zenodo record {RECORD_ID} ({len(files)} file(s)):")
        for name, size, md5, _ in files:
            sz = f"{size/1e6:.0f} MB" if size else "size ?"
            print(f"  {name:16} {sz:>9}  md5:{md5 or '?'}")
        return

    os.makedirs(a.out, exist_ok=True)
    total = sum(s for _, s, _, _ in files if s) / 1e9
    print(f"downloading {len(files)} cache file(s) (~{total:.2f} GB) into {a.out}/")
    fails = []
    for i, (name, size, md5, url) in enumerate(files, 1):
        st, msg = fetch(name, size, md5, url, a.out)
        print(f"[{i}/{len(files)}] {st} {msg}", flush=True)
        if st == "FAIL":
            fails.append(msg)
    if fails:
        print(f"\n{len(fails)} failed -- just re-run this script:\n  " + "\n  ".join(fails))
        sys.exit(1)
    print(f"\nAll {len(files)} caches ready in {a.out}/  -- now run: python3 run_coverage.py")


if __name__ == "__main__":
    main()
