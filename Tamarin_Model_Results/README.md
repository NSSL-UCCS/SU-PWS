# Formal Security Analysis (Tamarin)

Tamarin Prover model and machine‑checked results for the Trustworthy‑PWS /
SU‑PWS protocol. Running the model reproduces the eight security lemmas reported
in the paper.

## Files

| File | What it is |
|---|---|
| `trustworthy_pws_formal_analysis.spthy` | The protocol model (input). |
| `trustworthy_pws_formal_analysis_Output.spthy` | The same theory with the full proofs attached, as emitted by Tamarin (reference). |
| `trustworthy_pws_formal_analysis_Output_summary.txt` | The console summary of the proof run (reference). |

The model uses only Tamarin's built‑in heuristics — there is no oracle or tactic
file to supply.

## Requirements

- **Tamarin Prover 1.10.0** (the version used for the published results)
- **Maude 2.7.1** (Tamarin's backend; installed automatically by the methods below)
- A Unix‑like OS (Linux or macOS). ~8 GB RAM is comfortable.

Check your version after installing:

```bash
tamarin-prover --version      # expect: tamarin-prover 1.10.0, Maude 2.7.1
```

## Install Tamarin

Pick one. The official manual has full details:
https://tamarin-prover.github.io/manual/master/book/002_installation.html

**A. Homebrew (easiest, Linux or macOS)**
```bash
brew install tamarin-prover/tap/tamarin-prover
```

**B. Docker (no local toolchain)**
```bash
docker pull tamarin-prover/tamarin-prover:1.10.0
# run it with this folder mounted:
docker run --rm -it -v "$PWD":/work -w /work tamarin-prover/tamarin-prover:1.10.0 \
  tamarin-prover --prove trustworthy_pws_formal_analysis.spthy
```

**C. Build from source (Haskell stack)**
```bash
# install Maude 2.7.1 and GraphViz from your package manager first, then:
git clone https://github.com/tamarin-prover/tamarin-prover.git
cd tamarin-prover && git checkout 1.10.0
make default            # installs tamarin-prover to ~/.local/bin
```

## Run the proof

From inside this folder, prove all lemmas in batch and save both reference
outputs in one command:

```bash
tamarin-prover --prove trustworthy_pws_formal_analysis.spthy \
  --output=trustworthy_pws_formal_analysis_Output.spthy \
  | tee trustworthy_pws_formal_analysis_Output_summary.txt
```

- `--prove` proves every lemma and prints the summary to the console.
- `--output=...` writes the theory with the proofs attached.
- `tee` also saves the console summary. Omit the redirections to just see the result.

This is CPU‑bound and single‑run took about **44 minutes** (2620 s) on the
reference machine; expect tens of minutes to a couple of hours depending on
hardware. To prove a single lemma instead, use e.g.
`--prove=wormhole_resistance`.

### Interactive mode (optional)

To explore the proofs in the browser‑based GUI:

```bash
tamarin-prover interactive .
# then open http://127.0.0.1:3001 in a browser
```

## Expected result

All eight lemmas verify. The run should reproduce:

| Lemma | Type | Result |
|---|---|---|
| `aka_executability` | exists‑trace | verified |
| `cbe_key_delivery_executability` | exists‑trace | verified |
| `cbe_key_integrity` | all‑traces | verified |
| `alert_executability` | exists‑trace | verified |
| `alert_integrity` | all‑traces | verified |
| `wormhole_resistance` | all‑traces | verified |
| `lss_non_3GPP_executability` | exists‑trace | verified |
| `replay_resistance_check` | all‑traces | verified |

The `*_executability` lemmas (exists‑trace) confirm the protocol can run as
intended; the `*_integrity`, `wormhole_resistance`, and `replay_resistance`
lemmas (all‑traces) are the security guarantees, proven against a Dolev‑Yao
adversary with the additional capability of a compromised base station.
If every line reads `verified`, your run matches the committed reference output.
