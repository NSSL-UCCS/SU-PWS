#!/usr/bin/env python3
"""Foreground launcher: runs conus_coverage.py for each area basis, one after the
other, streaming progress live to the terminal and tee-ing it to run_log.txt.
Reports wall time, peak memory and exit code per basis.

Runs in the FOREGROUND -- it blocks until finished, so keep the terminal open
(wrap it in tmux/nohup yourself if you want to detach).

Area bases (each gets its own output folder under out/):
  out/land_greatlakes/  U.S. land (incl. inland water) + U.S. Great Lakes waters, no ocean
                        (9,498,045 km2; us_territory_land_greatlakes.gpkg)  <- used in the paper
  out/census_total/     Census total area = land + all water within U.S. boundaries
                        (inland, Great Lakes, coastal/territorial; 9,849,309 km2 =
                        Census ALAND+AWATER, 50 states + DC; us_territory_census_total.gpkg)
Macro names are identical in both, so the paper switches basis by changing one \\input.

Each out/<basis>/ holds: coverage_map_us.pdf, coverage_map_us.png,
coverage_table.csv, coverage_numbers.tex, coverage_basis.txt.
"""
import os, sys, shlex, subprocess, threading, time, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
py = os.path.join(HERE, ".venv", "bin", "python")
if not os.path.exists(py):
    py = "python3"
VARIANTS = [("land_greatlakes", "us_territory_land_greatlakes.gpkg"),
            ("census_total", "us_territory_census_total.gpkg")]
OPS = ["--op", "Verizon=fcc_data/verizon/*.zip",
       "--op", "AT&T=fcc_data/att/*.zip",
       "--op", "T-Mobile=fcc_data/tmobile/*.zip"]


def peak_rss_mb(pid, stop, out):
    """Poll /proc/<pid>/status once a second; record the peak VmRSS (MB)."""
    mx = 0
    while not stop.is_set():
        try:
            with open(f"/proc/{pid}/status") as f:
                for line in f:
                    if line.startswith("VmRSS:"):
                        mx = max(mx, int(line.split()[1]))   # kB
                        break
        except OSError:
            pass
        time.sleep(1)
    out[0] = mx // 1024                                      # -> MB


def main():
    log = open(os.path.join(HERE, "run_log.txt"), "w")

    def emit(s):
        sys.stdout.write(s); sys.stdout.flush()
        log.write(s); log.flush()

    runs = [(n, g) for n, g in VARIANTS if os.path.exists(os.path.join(HERE, g))]
    for n, g in VARIANTS:
        if (n, g) not in runs:
            emit(f"WARNING: {g} not found; skipping {n}\n")

    rc_all = 0
    for name, gpkg in runs:
        cmd = [py, "-u", "conus_coverage.py", "--out", f"out/{name}", "--cache", "cache",
               *OPS, "--states", os.path.join(HERE, gpkg)]
        emit(f"\n=== {name}: started {datetime.datetime.now():%Y-%m-%d %H:%M:%S} ===\n"
             f"  {' '.join(shlex.quote(c) for c in cmd)}\n")
        t0 = time.time()
        p = subprocess.Popen(cmd, cwd=HERE, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True, bufsize=1)
        peak = [0]; stop = threading.Event()
        mon = threading.Thread(target=peak_rss_mb, args=(p.pid, stop, peak), daemon=True)
        mon.start()
        for line in p.stdout:        # live stream to terminal + log
            emit(line)
        p.wait(); stop.set(); mon.join()
        dt = time.time() - t0
        emit(f"=== {name}: EXIT {p.returncode}  |  {dt/60:.1f} min  |  "
             f"peak RSS {peak[0]} MB  |  out/{name}/ ===\n")
        rc_all = rc_all or p.returncode

    emit(f"\nall finished {datetime.datetime.now():%Y-%m-%d %H:%M:%S}; "
         f"outputs in {HERE}/out/\n")
    sys.exit(rc_all)


if __name__ == "__main__":
    main()
