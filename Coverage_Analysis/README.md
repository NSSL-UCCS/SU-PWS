# Reproducing the terrestrial-coverage results

The coverage analysis (Section IX‑A) turns FCC Broadband Data Collection 4G‑LTE
hexagon maps for Verizon, AT&T and T‑Mobile into the per‑operator / union /
overlap coverage of U.S. territory, plus the coverage map. This folder ships the
code, the U.S.‑territory boundaries and reference outputs; the ~1.2 GB of
extracted hexagon caches are archived on Zenodo (too large for GitHub). You
reproduce the published numbers and maps by fetching those caches and running the
analysis on them.

## What's in the repo

| Item | Size | In git? |
|---|---|---|
| `fetch_caches.py`, `run_coverage.py`, `conus_coverage.py` | small | yes |
| `us_territory_land_greatlakes.gpkg`, `us_territory_census_total.gpkg` | 5 / 16 MB | yes |
| `out/` reference map, table, LaTeX macros | small | yes |
| `cache/` per‑operator res‑9 hexagon sets | 1.2 GB | no — on Zenodo (`.gitignore`) |

## Setup (do this first)

All scripts need Python 3.9+. Create a virtual environment **in this folder** and
install the geospatial packages the analysis uses:

```bash
cd Coverage_Analysis                 # this folder
python3 -m venv .venv                # create the virtual environment
source .venv/bin/activate            # activate it  (Windows: .venv\Scripts\activate)
python -m pip install numpy geopandas shapely h3 matplotlib
```

Confirm the packages import from inside the venv:

```bash
python -c "import numpy, geopandas, shapely, h3, matplotlib; print('env OK:', numpy.__file__)"
```

`numpy.__file__` should point **inside `.venv/`**. If it points at a system path
(`/usr/.../dist-packages`), the venv is not isolating — see the troubleshooting note.

- `fetch_caches.py` uses only the standard library, so it works even without the
  venv — but `conus_coverage.py` / `run_coverage.py` need the packages above.
- `run_coverage.py` automatically uses `.venv/bin/python` when the venv exists, so
  that step runs with the right packages whether or not the venv is active.
- Keep the venv activated for the commands below (your prompt shows `(.venv)`);
  run `deactivate` when you're finished.

> **Troubleshooting — `pip` breaks or packages import from a system path.**
> Some SDR/5G lab machines export `PYTHONPATH` (e.g. for `qcsuper` or srsRAN
> Python bindings), which leaks the system `dist-packages` into every venv and
> shadows the venv's own `pip` and packages. Symptoms: `pip` raises
> `ImportError: cannot import name 'cli'`, or `numpy` is missing even after you
> installed it. Recreate the venv with `PYTHONPATH` cleared:
>
> ```bash
> deactivate 2>/dev/null; rm -rf .venv
> echo "PYTHONPATH=$PYTHONPATH"     # if non-empty, that's the cause
> unset PYTHONPATH                  # for this shell; reopen a terminal to restore it
> python3 -m venv .venv && source .venv/bin/activate
> python -m pip install numpy geopandas shapely h3 matplotlib
> ```
>
> Avoid `pip install --upgrade pip` inside such a venv — upgrading pip while
> `PYTHONPATH` points at an older system pip is what breaks the `pip` script.

---

## Reproduce the results

The analysis caches each operator's covered area as a de‑duplicated set of H3
res‑9 cells (`cache/<Op>_<N>.npy`). `conus_coverage.py` consumes these directly,
so reproduction is just two things: fetch the three cache files (~1.2 GB) and run
the analysis on them.

The caches are archived on **Zenodo** (330–445 MB each, above GitHub's 100 MB
in‑tree file limit): **DOI: [10.5281/zenodo.25216958](https://doi.org/10.5281/zenodo.25216958)**
(record: <https://zenodo.org/records/25216958>).

Three steps, from this folder with the venv active:

```bash
# 1. download the three caches from Zenodo into cache/
python3 fetch_caches.py          # ~1.2 GB; resumable; verifies MD5 checksums
#    (optional) inspect the record without downloading:
#    python3 fetch_caches.py --list

# 2. (optional) confirm the caches landed
ls -lh cache/                    # Verizon_51.npy  ATT_51.npy  TMobile_50.npy

# 3. run the analysis on the caches (foreground; streams progress to the terminal)
python3 run_coverage.py          # computes both area bases, writes out/
```

`fetch_caches.py` reads the file list, sizes and MD5 checksums straight from the
Zenodo record (the DOI above), downloads each `.npy` into `cache/`, and verifies
its checksum; it is resumable, so re‑running it skips files already complete. If
your network blocks the Zenodo API, it falls back to the three known filenames.
You can also download the three files from the record page by hand into `cache/`
and skip to step 3.

**Approximate time:** the ~1.2 GB download takes a few minutes on a fast link —
longer on home broadband — and `fetch_caches.py` shows a live progress bar with
percentage, speed and ETA. With the caches in place, `run_coverage.py` computes
both bases in ~5 min total (~2–3 min each, peak RAM ≈1.7 GB).

> The raw FCC GeoPackages (~12.3 GB) are **not** needed to reproduce the results:
> the published caches are exactly what the paper's numbers were computed from.
> Each cache is the de‑duplicated set of res‑9 H3 cells extracted from the FCC
> Broadband Data Collection 4G‑LTE "as of June 30, 2025" release (public‑domain
> FCC data).

---

## Outputs — what you get and where

The run writes into `out/`, one subfolder per area basis:

```
out/land_greatlakes/   <- the basis used in the paper
out/census_total/
```

Each `out/<basis>/` folder contains:

| File | What it is |
|---|---|
| `coverage_table.csv` | per‑operator / union / pairwise‑overlap coverage numbers |
| `coverage_numbers.tex` | the same numbers as LaTeX macros, `\input` into the paper |
| `coverage_map_us.pdf`, `coverage_map_us.png` | the U.S. coverage map (vector / raster) |
| `coverage_basis.txt` | the exact area‑basis definition and caveats |

The repo already ships reference copies of these under `out/`, so you can diff
your run against the published numbers. `run_log.txt` (written next to the
scripts) records the command, live progress, per‑basis wall time, peak RAM and
exit code.

---

## Area basis

`run_coverage.py` runs two territory definitions; the paper uses
`out/land_greatlakes/` (U.S. land incl. inland water + U.S. Great Lakes waters,
no ocean; 9,498,045 km²). `out/census_total/` is the Census land+all‑water basis.
See `section_IX_A_revised.tex` and `out/<basis>/coverage_basis.txt` for the exact
definitions and caveats.
