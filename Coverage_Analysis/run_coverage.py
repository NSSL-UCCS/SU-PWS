#!/usr/bin/env python3
"""One-click launcher: runs conus_coverage.py in the background for each area basis,
logging to run_log.txt (progress, peak memory, exit code). Safe to close the window
that launched it; the job keeps running.

Area bases (each gets its own output folder with map, CSV table and LaTeX macros):
  out/land_greatlakes/  U.S. land (incl. inland water) + U.S. Great Lakes waters, no ocean
                        (9,498,045 km2; us_territory_land_greatlakes.gpkg)
  out/census_total/     Census total area = land + all water within U.S. boundaries
                        (inland, Great Lakes, coastal/territorial; 9,849,309 km2 =
                        Census ALAND+AWATER, 50 states + DC; us_territory_census_total.gpkg)
Macro names are the same in both, so the paper switches basis by changing one \\input.
"""
import os, shlex, subprocess, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
py = os.path.join(HERE, ".venv", "bin", "python")
if not os.path.exists(py):
    py = "python3"
VARIANTS = [("land_greatlakes", "us_territory_land_greatlakes.gpkg"),
            ("census_total", "us_territory_census_total.gpkg")]
OPS = ["--op", "Verizon=fcc_data/verizon/*.zip",
       "--op", "AT&T=fcc_data/att/*.zip",
       "--op", "T-Mobile=fcc_data/tmobile/*.zip"]

runs = []
for name, gpkg in VARIANTS:
    path = os.path.join(HERE, gpkg)
    if not os.path.exists(path):
        print(f"WARNING: {gpkg} not found; skipping {name}")
        continue
    cmd = [py, "-u", "conus_coverage.py", "--out", f"out/{name}", "--cache", "cache",
           *OPS, "--states", path]
    runs.append((name, " ".join(shlex.quote(c) for c in cmd)))

body = ""
for name, cmd in runs:
    body += f"""
echo "=== {name}: started $(date) ==="
{cmd} &
P=$!
MAX=0
while kill -0 $P 2>/dev/null; do
  R=$(ps -o rss= -p $P 2>/dev/null | tr -d ' ')
  if [ -n "$R" ] && [ "$R" -gt "$MAX" ]; then MAX=$R; fi
  sleep 5
done
wait $P; RC=$?
echo "{name}: PEAK RSS $((MAX/1024)) MB"
echo "{name}: EXIT CODE $RC"
"""
script = "free -m\n" + body + 'echo "=== all finished $(date) ==="\n'
log = open(os.path.join(HERE, "run_log.txt"), "w")
subprocess.Popen(["bash", "-c", script], cwd=HERE, stdout=log, stderr=subprocess.STDOUT,
                 stdin=subprocess.DEVNULL, start_new_session=True)
print(f"{datetime.datetime.now():%H:%M:%S} started {len(runs)} run(s) in background "
      f"({', '.join(n for n, _ in runs)}); log: {HERE}/run_log.txt")
