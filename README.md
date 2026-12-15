# SU‑PWS — Reproducibility Artifacts

This repository holds the artifacts for reproducing the results in our TDSC
journal paper, *Secure and Ubiquitous Public Warning Alert Delivery Protocol in
5G* (SU‑PWS), which extends our IEEE ICDCS 2026 Trustworthy‑PWS (T‑PWS) work. It
collects the two self‑contained pieces a reader needs to re‑run and verify the
paper's claims: the **formal security analysis** and the **terrestrial coverage
analysis**. Each lives in its own directory with its own step‑by‑step README.

## Directories

| Directory | Purpose | Guide |
|---|---|---|
| `Tamarin_Model_Results/` | The Tamarin Prover model and machine‑checked proofs of the protocol's security properties — the eight lemmas (executability, key integrity, alert integrity, wormhole and replay resistance) proven against a Dolev‑Yao adversary with a compromised base station. | [Tamarin_Model_Results/README.md](Tamarin_Model_Results/README.md) |
| `Coverage_Analysis/` | The terrestrial‑coverage analysis (Section IX‑A): turns FCC Broadband Data Collection 4G‑LTE hexagon maps for Verizon, AT&T and T‑Mobile into the per‑operator / union / overlap coverage of U.S. territory, plus the coverage map. | [Coverage_Analysis/README.md](Coverage_Analysis/README.md) |

## Reproducing

The two analyses are independent — start with whichever you need:

- **Formal analysis** needs Tamarin Prover 1.10.0 (install options in its README);
  one command proves all lemmas and reproduces the committed reference output.
- **Coverage analysis** needs Python 3.9+ and a few geospatial packages; it fetches
  the ~1.2 GB hexagon caches from Zenodo
  (DOI [10.5281/zenodo.25216958](https://doi.org/10.5281/zenodo.25216958)) and runs
  in a few minutes.

Follow the per‑directory README for exact prerequisites, commands, expected
run times and where the outputs land.
