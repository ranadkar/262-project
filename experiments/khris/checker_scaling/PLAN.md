# RV1 plan

Spec and pre-registration: `REQUEST.md`. Running log: `PROGRESS.md`.

## Stages

1. **Reconnaissance** (done 2026-12-07). Read both checkers' APIs; map verify, admissible set and
   setup to calls with file and line (REQUEST.md §3); check which templates both languages
   express (§4.2); one single-run feasibility probe at four corner points
   (`results/recon/feasibility_2026-12-07.txt`, development data).
2. **Folder, runtime, vendor** (done). `vendor/` copied from P1 (ACORN) and KV6 (ContrAgent),
   verified against the pinned commits (`scripts/verify_vendor.py` → `results/gates/vendor.json`).
   `.runtime` symlinks to KV2's venv and SOP-Bench packs; no new packages.
3. **Red tests, then code** (done). `tests/` written and run red first
   (`results/tests/red_2026-12-07.txt`), then `scripts/oracle.py`, `generator.py`, `checkers.py`,
   `timing.py`, `sweep.py`, `make_grids.py`, `gate_g1.py`, `part_a_contragent.py`,
   `part_a_acorn.py`.
4. **Gates on the pilot** (this checkpoint). G1 battery; G2 on all Part A episodes with no timing
   reps (fidelity only) plus a timed Part A pilot on a subset; pilot grid
   (`configs/grid_pilot.json`, 9 points, 10 reps) for all four variants; G3 = base point twice in
   separate processes; G4 from the noise-floor rows. Pilot numbers are development data.
5. **Stop and report** to the planning session: API map, template expressibility, design changes,
   gate results, pilot timings and the run-time estimate, open choices.
6. After approval: freeze `configs/grid_full.json` and `scripts/analysis.py`, run the sweep
   (one process per variant, sequential, nothing else running), Part A timed runs, analysis,
   README (results first), checksums, completion; then the root `AGENTS.md` entry.

## Commands

```
sh reproduce.sh test        # unit + equivalence tests
sh reproduce.sh vendor      # vendor check
sh reproduce.sh g1          # gate G1
sh reproduce.sh pilot       # pilot grid, all variants (development data)
sh reproduce.sh g3          # base point twice, separate processes
sh reproduce.sh g2          # Part A fidelity, no timing reps
sh reproduce.sh part_a_pilot
```
