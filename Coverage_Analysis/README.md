# Reproducing the terrestrial-coverage results

The coverage analysis (Section IX‑A) turns FCC Broadband Data Collection 4G‑LTE
hexagon maps for Verizon, AT&T and T‑Mobile into the per‑operator / union /
overlap coverage of U.S. territory, plus the coverage map. This folder ships the
code, the file manifest, and the U.S.‑territory boundaries. The raw FCC data
(12.3 GB) and the extracted hexagon caches (~1.2 GB) are **not** in the repo —
they are too large — so there are two ways to reproduce the results.

## What's in the repo

| Item | Size | In git? |
|---|---|---|
| `conus_coverage.py`, `run_coverage.py`, `fetch_fcc_data.py` | small | yes |
| `fcc_manifest.csv` (152 files, provider ids, exact byte sizes) | 13 KB | yes |
| `us_territory_land_greatlakes.gpkg`, `us_territory_census_total.gpkg` | 5 / 16 MB | yes |
| `out/` reference map, table, LaTeX macros | small | yes |
| `fcc_data/` raw FCC GeoPackages | 12.3 GB | no (`.gitignore`) |
| `cache/` per‑operator res‑9 hexagon sets | 1.2 GB | no (`.gitignore`) |

Environment (both options):
```bash
python3 -m venv .venv && . .venv/bin/activate
pip install numpy geopandas shapely h3 matplotlib
```

---

## Option A — Reproduce from source (exact, authoritative)

Download the raw FCC data and regenerate everything. This yields the exact
published numbers and maps.

```bash
python3 fetch_fcc_data.py        # downloads 152 files (~12.3 GB) into fcc_data/
python3 run_coverage.py          # builds caches, computes both area bases, writes out/
```

- `fetch_fcc_data.py` pulls the exact files in `fcc_manifest.csv` from the FCC
  endpoint, is resumable, and skips files already complete. If the FCC endpoint
  refuses the automated request (HTTP 403), download the per‑state "Hexagon
  Coverage – GeoPackage" files manually from
  `https://broadbandmap.fcc.gov/data-download/data-by-provider` (version jun2025)
  and point the script at them: `python3 fetch_fcc_data.py --reuse ~/Downloads`.
- Expect a multi‑GB download plus tens of minutes of computation; peak RAM and
  timings are logged to `run_log.txt`.

**Cost:** ~12.3 GB download. **Fidelity:** exact.

---

## Option B — Reproduce from the published hexagon caches (exact, no 12 GB)

The analysis caches each operator's covered area as a de‑duplicated set of H3
res‑9 cells (`cache/<Op>_<N>.npy`). `conus_coverage.py` uses these directly and
needs the raw FCC data only to build them, so you can skip the 12.3 GB download:
fetch the three cache files (~1.2 GB total) and run the analysis on them.

The caches are archived on **Zenodo** (they are 330–445 MB each, above GitHub's
100 MB in‑tree file limit): **DOI: `<add Zenodo DOI here>`** (record:
`<add Zenodo record URL here>`).

```bash
mkdir -p cache
# from the Zenodo record, download into cache/ :
#   Verizon_51.npy   ATT_51.npy   TMobile_50.npy
python3 run_coverage.py          # finds the caches, skips the download, writes out/
```

**Cost:** ~1.2 GB download. **Fidelity:** exact (identical to Option A).

> Putting the exact caches *inside* the repo instead would require Git LFS
> (they exceed the 100 MB/file limit). The Zenodo DOI is the cleaner home and
> gives the dataset a citable, versioned record; cite it in the paper's data‑
> availability statement.

---

## Optional — Lightweight in‑repo data (approximate, no download)

If you want files committed directly in the repo tree so a reader can run the
analysis with no external download, downsample the hexagon caches to a coarser
H3 resolution with `reduce_cache.py`:

```bash
# 1. make the reduced caches (run once, needs the res-9 caches present)
python3 reduce_cache.py --res 7                 # cache/ (res-9) -> cache_reduced/ (res-7)

# 2. run the analysis on them with the matching --cache-res
python3 conus_coverage.py --out out/land_greatlakes_res7 \
    --cache cache_reduced --cache-res 7 \
    --op Verizon='fcc_data/verizon/*.zip' \
    --op 'AT&T=fcc_data/att/*.zip' \
    --op 'T-Mobile=fcc_data/tmobile/*.zip' \
    --states us_territory_land_greatlakes.gpkg
```

`conus_coverage.py` finds no raw zips at those globs and falls back to the reduced
caches in `cache_reduced/`; `--cache-res 7` tells it the cells are res‑7 so the
areas are computed correctly. Only the committed `cache_reduced/*.npy` and the
territory `.gpkg` are needed — no FCC download.

This cuts each file ~49× (res‑7) or ~7× (res‑8), bringing them to a few MB / tens
of MB — comfortably under 100 MB. Operator **total** footprints and the SU‑PWS
**union** reproduce closely, but the exclusive/pairwise **overlap** percentages
are computed at res‑9 in the paper, so a coarser grid shifts them slightly (less
at `--res 8`, more at `--res 7`). Treat this as a quick‑look reproduction, not the
exact published breakdown — for exact numbers use Option A or B.

---

## Area basis

`run_coverage.py` runs two territory definitions; the paper uses
`out/land_greatlakes/` (U.S. land incl. inland water + U.S. Great Lakes waters,
no ocean; 9,498,045 km²). `out/census_total/` is the Census land+all‑water basis.
See `section_IX_A_revised.tex` and `out/<basis>/coverage_basis.txt` for the exact
definitions and caveats.
