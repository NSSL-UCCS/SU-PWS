#!/usr/bin/env python3
"""
Per-operator vs. combined (SU-PWS) land coverage in the U.S., including Alaska,
from FCC BDC provider-specific 4G LTE H3 hexagon files (one file per state).

Low-memory version: files are read one at a time into compact uint64 arrays cached on
disk (--cache), and the union / map are computed one H3 base cell at a time, so peak
RAM stays around 1-2 GB (the largest single step is de-duplicating one operator).

Run (inside the venv):
  python conus_coverage.py --out out --states cb_2023_us_state_5m.shp \
      --op "Verizon=fcc_data/verizon/*.zip" --op "AT&T=fcc_data/att/*.zip" \
      --op "T-Mobile=fcc_data/tmobile/*.zip" \
      [--share Verizon=0.36 --share AT&T=0.31 --share T-Mobile=0.33]

--states (Census cb_2023_us_state_500k.zip or .shp) is used both to draw the land and to
drop coverage outside it. Percentages are of the area of that boundary. Pass the
us_territory_land_greatlakes.gpkg file (Census shoreline-clipped states + U.S. Great Lakes
waters) to count land, inland water and the U.S. Great Lakes but no ocean.

Outputs: coverage_table.csv, coverage_numbers.tex (LaTeX macros), coverage_map_us.pdf/png

Granularity
  * Numbers: exact on FCC res-9 hexagons (~0.105 km^2), each operator de-duplicated
    across state files; union / intersections by set operations.
  * Map: hexes binned into --pixel-km squares in an equal-area projection per region
    (CONUS 5070, Alaska 3338, Hawaii 102007). A pixel is coloured only if >= --min-frac
    of it is covered, with the category holding most of that area, so coloured area
    matches the reported percentages (the FCC web view at national zoom does not).
"""
import argparse, glob, os, sys, time
import numpy as np
import pandas as pd
import h3.api.basic_int as h3
import shapely

LAND = {"CONUS": 7_653_004.0, "Alaska": 1_477_953.0, "Hawaii": 16_635.0}   # Census, km^2
LAND["All U.S."] = sum(LAND.values())
REGIONS = ["CONUS", "Alaska", "Hawaii"]
# --basis fcc: Census TOTAL area (land + all water incl. coastal/territorial, TIGER 2023 ALAND+AWATER)
CENSUS_TOTAL = {"CONUS": 8_096_533.0, "Alaska": 1_724_364.0, "Hawaii": 28_412.0}
# Area base implied by the FCC website national figures (Verizon 60.02 %, AT&T 57.23 %,
# T-Mobile 45.02 % of 6,008,698 / 5,747,690 / 4,513,043 km2 -> 10.011 / 10.043 / 10.025 M km2;
# mean). The FCC does not document this base; it is only available nationally.
FCC_IMPLIED_US_KM2 = 10_026_277.0
PROJ = {"CONUS": "EPSG:5070", "Alaska": "EPSG:3338", "Hawaii": "ESRI:102007"}
BBOX = {"CONUS": (24.3, 49.5, -125.0, -66.8), "Alaska": (51.0, 71.6, -179.0, -129.9),
        "Hawaii": (18.8, 22.4, -160.4, -154.7)}           # lat0, lat1, lng0, lng1 (map extent)
# one colour per operator combination (bitmask: 1=op0, 2=op1, 4=op2)
# Inset label positions, as fractions of each inset's width (x) and height (y),
# measured from the inset's top-left corner. Increase x to move a label right,
# increase y to move it down.
LABEL_POS = {"Alaska": (0.35, 0.0), "Hawaii": (0.30, -0.15)}
COLORS = {7: "#8db89c", 3: "#c8cd8f", 5: "#a9c4e8", 6: "#f2c98f",
          1: "#8a7bd6", 2: "#e5797c", 4: "#cf6fb2"}
HEXLUT = np.zeros(256, np.uint64)
for i, ch in enumerate(b"0123456789abcdef"):
    HEXLUT[ch] = i
    HEXLUT[ord(chr(ch).upper())] = i


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


# ---------------------------------------------------------------- reading
def hexstr_to_u64(arr):
    """Vectorised '892aa840827ffff' -> uint64 (no per-row Python objects kept)."""
    b = np.asarray(arr, dtype="S16")
    n = b.dtype.itemsize
    c = b.view(np.uint8).reshape(-1, n)
    v = np.zeros(len(b), np.uint64)
    for i in range(n):
        col = c[:, i]
        live = col != 0
        v = np.where(live, (v << np.uint64(4)) | HEXLUT[col], v)
    return v


def read_h3(path):
    import pyogrio
    src = "/vsizip/" + os.path.abspath(path) if path.lower().endswith(".zip") else path
    fields = list(pyogrio.read_info(src)["fields"])
    col = next((c for c in fields if "h3" in c.lower()), None)
    if col is None:
        sys.exit(f"{path}: no H3 column. Download the hexagon version, not raw coverage.")
    df = pyogrio.read_dataframe(src, columns=[col], read_geometry=False)
    s = df[col].dropna().to_numpy()
    del df
    return np.unique(hexstr_to_u64(s))


def operator_cells(name, pattern, cache):
    """Sorted unique uint64 res-9 cells for one operator, cached as .npy."""
    files = sorted(glob.glob(pattern, recursive=True))
    tag = "".join(ch for ch in name if ch.isalnum())
    if not files:                       # raw FCC zips deleted: use the extracted cache
        cached = sorted(glob.glob(os.path.join(cache, f"{tag}_*.npy")))
        if cached:
            log(f"{name}: no FCC files at {pattern}; using cache {cached[-1]}")
            return np.load(cached[-1], mmap_mode="r")
        sys.exit(f"no files match {pattern} and no cache for {name} in {cache}")
    out = os.path.join(cache, f"{tag}_{len(files)}.npy")
    if os.path.exists(out):
        log(f"{name}: using cache {out}")
        return np.load(out, mmap_mode="r")
    parts = []
    for k, f in enumerate(files, 1):
        parts.append(read_h3(f))
        log(f"  {name} {k}/{len(files)} {os.path.basename(f)}  ({len(parts[-1]):,} hexes)")
    cells = np.unique(np.concatenate(parts)); del parts
    np.save(out, cells)
    log(f"{name}: {len(cells):,} unique res-9 hexes -> {out}")
    del cells
    return np.load(out, mmap_mode="r")


# ---------------------------------------------------------------- H3 helpers
def base_cell(h):
    return ((h >> np.uint64(45)) & np.uint64(0x7F)).astype(np.int64)


def parent_vec(h, p):
    tail = np.uint64(sum(7 << (3 * (15 - r)) for r in range(p + 1, 16)))
    res_mask = np.uint64(0xF) << np.uint64(52)
    return (h & ~res_mask) | (np.uint64(p) << np.uint64(52)) | tail


def region_of(lat, lng):
    ak = (lat > 51) | ((lat > 50) & (lng < -129)) | ((lat > 50) & (lng > 170))
    hi = (lat > 18) & (lat < 23.5) & (lng > -161) & (lng < -154)
    co = (lat > 24.3) & (lat < 49.5) & (lng > -125) & (lng < -66.8)
    return np.select([ak, hi, co], [1, 2, 0], -1)          # index into REGIONS, -1 = territory


# ---------------------------------------------------------------- land mask
def load_land(path):
    """Census cartographic-boundary states (shoreline-clipped) -> prepared land geometry
    per region index. Accepts the .shp or the downloaded .zip."""
    import geopandas as gpd
    st = gpd.read_file(path).to_crs(4326)
    if "STUSPS" not in st.columns:
        sys.exit(f"{path}: needs a STUSPS column")
    st = st[~st.STUSPS.isin(["PR", "VI", "GU", "MP", "AS"])]
    land, areas = {}, {}
    for r, sel in ((0, ~st.STUSPS.isin(["AK", "HI"])), (1, st.STUSPS == "AK"), (2, st.STUSPS == "HI")):
        areas[REGIONS[r]] = st[sel].to_crs(PROJ[REGIONS[r]]).area.sum() / 1e6
        g = shapely.union_all(st[sel].geometry.values)
        shapely.prepare(g)
        land[r] = g
    log(f"territory mask loaded from {os.path.basename(path)}: " +
        ", ".join(f"{k} {v:,.0f} km2" for k, v in areas.items()))
    return land, areas


# ---------------------------------------------------------------- pixel grids
class Grid:
    def __init__(self, reg, px_km, ncat):
        from pyproj import Transformer
        self.tr = Transformer.from_crs(4326, PROJ[reg], always_xy=True)
        la0, la1, lo0, lo1 = BBOX[reg]
        la, lo = np.meshgrid(np.linspace(la0, la1, 60), np.linspace(lo0, lo1, 120))
        x, y = self.tr.transform(lo.ravel(), la.ravel())
        self.px = px_km * 1000
        self.x0, self.y0 = x.min() - self.px, y.min() - self.px
        self.W = int((x.max() - self.x0) // self.px) + 2
        self.H = int((y.max() - self.y0) // self.px) + 2
        self.acc = np.zeros((ncat, self.H, self.W), np.float32)

    def add(self, lat, lng, cat, km2):
        x, y = self.tr.transform(lng, lat)
        ix = ((x - self.x0) // self.px).astype(np.int64)
        iy = ((y - self.y0) // self.px).astype(np.int64)
        ok = (ix >= 0) & (ix < self.W) & (iy >= 0) & (iy < self.H)
        np.add.at(self.acc, (cat[ok], iy[ok], ix[ok]), km2[ok])

    def extent(self):
        return (self.x0, self.x0 + self.W * self.px, self.y0, self.y0 + self.H * self.px)


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--op", action="append", required=True, help="Name=glob")
    ap.add_argument("--share", action="append", default=[], help="Name=subscriber share")
    ap.add_argument("--states", help="Census state boundary shapefile (land outline)")
    ap.add_argument("--out", default="out")
    ap.add_argument("--cache", default="cache", help="folder for per-operator .npy caches")
    ap.add_argument("--cache-res", type=int, default=9,
                    help="H3 resolution of the cached cells: 9 = full (default); 7 or 8 for the "
                         "reduced caches made by reduce_cache.py (approximate, lightweight reproduction)")
    ap.add_argument("--pixel-km", type=float, default=3.0)
    ap.add_argument("--min-frac", type=float, default=0.5)
    ap.add_argument("--basis", choices=["territory", "fcc"], default="territory",
                    help="territory: mask to --states, divide by its area. fcc: no mask (all reported "
                         "coverage incl. ocean), divide by Census total area per region and by the "
                         "FCC-implied 10.03 M km2 nationally (--states then only draws outlines)")
    ap.add_argument("--macro-prefix", default="cov", help="LaTeX macro prefix, e.g. cov or fcc")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True); os.makedirs(a.cache, exist_ok=True)

    names, sets = [], []
    for spec in a.op:
        name, pat = spec.split("=", 1)
        names.append(name); sets.append(operator_cells(name, pat, a.cache))
    n = len(names)
    cats = list(range(1, 1 << n))             # every operator combination

    def cat_index(bits):
        return (bits - 1).astype(np.int64)

    # area[region, bitmask] in km^2
    area = np.zeros((len(REGIONS), 1 << n))
    grids = {r: Grid(r, a.pixel_km, len(cats)) for r in REGIONS}

    if a.basis == "fcc":
        land, denom = None, dict(CENSUS_TOTAL)
        denom["All U.S."] = FCC_IMPLIED_US_KM2
        denom["All U.S. (Census total)"] = sum(CENSUS_TOTAL.values())
        log("basis fcc: no mask; regions / Census total area, nation / FCC-implied 10,026,277 km2")
    else:
        land, denom = load_land(a.states) if a.states else (None, dict(LAND))
        denom["All U.S."] = sum(denom[r] for r in REGIONS)
    raw = np.zeros(n)                          # covered km2 per operator, before masking
    if land is None and a.basis == "territory":
        log("WARNING: no --states given: coverage over water is counted (percentages inflated)")

    bcs = [base_cell(np.asarray(s[[0, -1]])) for s in sets]
    lo_bc, hi_bc = min(b[0] for b in bcs), max(b[1] for b in bcs)
    def bounds(s, b, d):
        lo = (np.uint64(1) << np.uint64(59)) | (np.uint64(a.cache_res) << np.uint64(52)) | \
             (np.uint64(b) << np.uint64(45)) | (np.uint64(d) << np.uint64(42))
        return np.searchsorted(s, lo), np.searchsorted(s, lo + (np.uint64(1) << np.uint64(42)))

    water = np.zeros(len(REGIONS))
    for b in range(lo_bc, hi_bc + 1):
      for d in range(7):                       # res-1 child digit: 7 smaller chunks per base cell
        chunks = []
        for s in sets:
            i0, i1 = bounds(s, b, d)
            chunks.append(np.asarray(s[i0:i1]))
        if not any(len(c) for c in chunks):
            continue
        u = chunks[0]
        for c in chunks[1:]:
            u = np.union1d(u, c)
        bit = np.zeros(len(u), np.int64)
        for i, c in enumerate(chunks):
            bit[np.searchsorted(u, c)] |= (1 << i)
        del chunks
        key = (parent_vec(u, a.cache_res - 1) & ~np.uint64(7)) | bit.astype(np.uint64)
        nhex = len(u); del u, bit
        key, cnt = np.unique(key, return_counts=True)
        kbit = (key & np.uint64(7)).astype(np.int64)
        up, inv = np.unique(key | np.uint64(7), return_inverse=True)
        del key
        a8 = np.fromiter((h3.cell_area(int(x), "km^2") for x in up), float, len(up))
        ll = np.fromiter((c for x in up for c in h3.cell_to_latlng(int(x))), float, 2 * len(up)).reshape(-1, 2)
        ureg = region_of(ll[:, 0], ll[:, 1])
        km2all = cnt * a8[inv] / 7.0
        for i in range(n):
            raw[i] += km2all[((kbit >> i) & 1) == 1].sum()
        if land is not None:                    # keep only res-8 cells whose centre is on land
            onland = np.zeros(len(up), bool)
            for r, geom in land.items():
                m = ureg == r
                if m.any():
                    onland[m] = shapely.contains_xy(geom, ll[m, 1], ll[m, 0])
            km2u = a8 / 7.0
            for r in range(len(REGIONS)):
                water[r] += (cnt * km2u[inv])[(ureg[inv] == r) & ~onland[inv]].sum()
            ureg = np.where(onland, ureg, -1)
        km2 = cnt * a8[inv] / 7.0
        reg = ureg[inv]
        for r in range(len(REGIONS)):
            m = reg == r
            if not m.any():
                continue
            np.add.at(area[r], kbit[m], km2[m])
            grids[REGIONS[r]].add(ll[inv[m], 0], ll[inv[m], 1], cat_index(kbit[m]), km2[m])
        log(f"base cell {b:3d}.{d}: {nhex:,} hexes")
    if land is not None:
        log("covered area dropped as water (km^2): " +
            ", ".join(f"{r} {w:,.0f}" for r, w in zip(REGIONS, water)))

    # ---- numbers: covered area (km2) and share (%) for every operator combination
    bits = np.arange(1 << n)
    def combo(b):
        ops = [names[i] for i in range(n) if b >> i & 1]
        return "All three" if len(ops) == n else (" + ".join(ops) if len(ops) > 1 else f"{ops[0]} only")
    order = [7, 3, 5, 6, 1, 2, 4] if n == 3 else list(range((1 << n) - 1, 0, -1))
    km, pc = {}, {}
    for reg in denom:
        A = area.sum(0) if reg.startswith("All U.S.") else area[REGIONS.index(reg)]
        k = {}
        for i, nm in enumerate(names):                       # each operator's whole footprint
            k[f"{nm} (total)"] = A[(bits & (1 << i)) > 0].sum()
        for b in order:                                      # exclusive combinations (map colours)
            k[combo(b)] = A[b]
        k["SU-PWS union"] = A[bits > 0].sum()
        k["No terrestrial coverage"] = denom[reg] - k["SU-PWS union"]
        k["Total area (basis)"] = denom[reg]
        km[reg] = k
        p_ = {key: 100 * v / denom[reg] for key, v in k.items()}
        p_["Gain pp"] = p_["SU-PWS union"] - max(p_[f"{nm} (total)"] for nm in names)
        pc[reg] = p_
    kmt, pct_t = pd.DataFrame(km), pd.DataFrame(pc)
    both = pd.concat({"km2": kmt.round(0), "%": pct_t.round(2)}, axis=1).swaplevel(axis=1)
    both = both[[c for reg in kmt.columns for c in ((reg, "km2"), (reg, "%"))]]
    both.to_csv(os.path.join(a.out, "coverage_table.csv"))
    show = both.copy().astype(object)
    for c in show.columns:
        show[c] = [("" if pd.isna(v) else (f"{v:,.0f}" if c[1] == "km2" else f"{v:.2f}")) for v in both[c]]
    with pd.option_context("display.width", 200, "display.max_columns", 20):
        print(show.to_string())
    print("check: union = sum of the 7 combinations; operator total = its 4 combinations; % = km2 / total area")
    print("raw covered area before masking (compare with FCC Provider Summary area_stationary):")
    for i, nm in enumerate(names):
        print(f"  {nm}: {raw[i]:,.0f} km2")
    with open(os.path.join(a.out, "coverage_basis.txt"), "w") as f:
        f.write("area basis km2: " + repr({k: round(v) for k, v in denom.items()}) + "\n")
        f.write("raw covered km2 (unmasked): " + repr({nm: round(raw[i]) for i, nm in enumerate(names)}) + "\n")
    mac = lambda s: "".join(ch for ch in s.title() if ch.isalpha())
    pre = a.macro_prefix
    with open(os.path.join(a.out, "coverage_numbers.tex"), "w") as f:
        for reg in pct_t.columns:
            for key, v in pct_t[reg].items():
                f.write(f"\\newcommand{{\\{pre}{mac(reg)}{mac(key)}}}{{{v:.2f}\\%}}\n")
            for key, v in kmt[reg].items():                  # e.g. \covConusVerizonTotalKm
                f.write(f"\\newcommand{{\\{pre}{mac(reg)}{mac(key)}Km}}{{{v:,.0f}}}\n".replace(",", "{,}"))

    draw_map(grids, names, cats, a)


def draw_map(grids, names, cats, a):
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import to_rgba
    from matplotlib.patches import Patch
    states = None
    if a.states:
        import geopandas as gpd
        states = gpd.read_file(a.states)
        states = states[~states.STUSPS.isin(["PR", "VI", "GU", "MP", "AS"])]
    pal = np.array([to_rgba(COLORS[c]) for c in cats])
    fig = plt.figure(figsize=(11, 6.2))
    # main map shifted right; legend top-left; Alaska and Hawaii insets bottom-left
    axes = {"CONUS": fig.add_axes([0.19, 0.10, 0.81, 0.89]),
            "Alaska": fig.add_axes([0.00, 0.01, 0.29, 0.40]),
            "Hawaii": fig.add_axes([0.235, 0.01, 0.16, 0.17])}
    for reg, ax in axes.items():
        g = grids[reg]
        lims = None
        if states is not None:
            sel = {"CONUS": ~states.STUSPS.isin(["AK", "HI"]),
                   "Alaska": states.STUSPS == "AK", "Hawaii": states.STUSPS == "HI"}[reg]
            st = states[sel].to_crs(PROJ[reg])
            st.plot(ax=ax, color="white", edgecolor="none", zorder=0)
            st.boundary.plot(ax=ax, color="0.55", linewidth=0.3, zorder=3)
            if reg == "Hawaii":                            # main islands only
                from shapely.geometry import box as _box
                st = st.clip(gpd.GeoSeries([_box(-160.6, 18.8, -154.7, 22.4)], crs=4326).to_crs(PROJ[reg]))
            bx0, by0, bx1, by1 = st.total_bounds          # fit the panel to the outline
            px, py = 0.01 * (bx1 - bx0), 0.01 * (by1 - by0)
            lims = (bx0 - px, bx1 + px, by0 - py, by1 + py)
        covered = g.acc.sum(0)
        keep = covered >= a.min_frac * a.pixel_km ** 2
        img = np.zeros(covered.shape + (4,))
        img[keep] = pal[g.acc.argmax(0)[keep]]
        ax.imshow(img[::-1], extent=g.extent(), interpolation="nearest", zorder=2)
        x0, x1, y0, y1 = lims or g.extent(); ax.set_xlim(x0, x1); ax.set_ylim(y0, y1)
        ax.set_aspect("equal"); ax.set_axis_off()
        ax.set_anchor({"CONUS": "E", "Alaska": "SW", "Hawaii": "S"}[reg])
        if reg != "CONUS":
            fx, fy = LABEL_POS[reg]
            ax.text(x0 + fx * (x1 - x0), y1 - fy * (y1 - y0), reg, fontsize=9, va="top", ha="left")
    fig.patch.set_facecolor("#e9eef2")
    n = len(names)
    def lab(b):
        ops = [names[i] for i in range(n) if b >> i & 1]
        return "All three operators" if len(ops) == n else (" + ".join(ops) if len(ops) > 1 else f"{ops[0]} only")
    order = [7, 3, 5, 6, 1, 2, 4] if n == 3 else cats
    h = [Patch(color=COLORS[b], label=lab(b)) for b in order]
    h.append(Patch(facecolor="white", edgecolor="0.55", label="No terrestrial coverage"))
    fig.legend(handles=h, loc="upper left", bbox_to_anchor=(0.005, 0.995), frameon=False, fontsize=10,
               title="SU-PWS secure-alert coverage\n= all coloured areas", title_fontsize=10,
               alignment="left")
    for ext, kw in (("pdf", {}), ("png", {"dpi": 200})):
        fig.savefig(os.path.join(a.out, f"coverage_map_us.{ext}"), facecolor=fig.get_facecolor(), bbox_inches="tight", pad_inches=0.1, **kw)
    log("wrote", a.out)


if __name__ == "__main__":
    main()
