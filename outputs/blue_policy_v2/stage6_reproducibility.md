# Stage 6 reproducibility instructions

## Environment
- CPU-only Python 3 standard library project (no GPU / external ML stack required).
- Branch: `feature/blue-policy-experiments`
- Source revision at packaging: `21cced7ae2146cddbe26f1b45e5d937a85d8ce26`

## Do not overwrite legacy pilots
Keep using `outputs/blue_policy_v2/` for Stages 3–6. Do **not** overwrite:
- `outputs/results_summary.md`
- `outputs/seeded_episodes.csv`

## Frozen calibration
- File: `outputs/blue_policy_v2/calibration.json`
- Development seeds: 30000–30079
- Evaluation seed start (Stage 4): 70000
- Quality used for threshold selection: medium
- Target containment: 0.85

## Stage 4 Blue-policy evaluation (already run)
```bash
python3 -m unittest discover -s tests -v
python3 calibrate_blue_policy_v2.py --development-episodes 80 --out-dir outputs/blue_policy_v2
python3 run_blue_policy_v2.py --evaluation-episodes 500 --out-dir outputs/blue_policy_v2
python3 analyze_blue_policy_v2.py --expected-rows 28500 --out-dir outputs/blue_policy_v2
```
Expected rows: 28500 (actual 28500).

## Stage 5 scripted vs learned Red (already run)
```bash
python3 run_red_comparison_v2.py --train-episodes 250 --training-seeds 5 \
  --evaluation-episodes 100 --out-dir outputs/blue_policy_v2
python3 analyze_red_comparison_v2.py --out-dir outputs/blue_policy_v2
```
Eval seeds start at 80000 (disjoint from Stage 4).

## Stage 6 replays (locked seeds)
Seeds were fixed **before** inspecting outcomes:
- Provocation: seed **70123**, target shared_service, medium quality
- Genuine: seed **70456**, target shared_service, medium quality

```bash
python3 export_stage6_replays.py --out-dir outputs/blue_policy_v2
python3 package_section7_findings.py --out-dir outputs/blue_policy_v2
```

## View animated replays
```bash
python3 -m http.server 8000
```
Then open:
- Provocation (default): http://localhost:8000/viewer/
- Or use **OPEN REPLAY JSON** and choose:
  - `outputs/blue_policy_v2/replay_provocation_seed70123.json`
  - `outputs/blue_policy_v2/replay_genuine_seed70456.json`
  - `viewer/replay.json` / `viewer/replay_genuine.json` (copies)

Keyboard: ←/→ seek, Space play/pause.

## Independent verification checklist
1. `python3 -m unittest discover -s tests -v`
2. Confirm Stage 4 `evaluation_episodes.csv` still has 28500 data rows.
3. Confirm Stage 6 manifest reconciliation notes match Python metrics.
4. Load both replay JSON files in the viewer; spot-check a quiet turn shows **No new alert**.
5. Spot-check a work row shows LOCAL/SHARED, dependencies, and Blue/Red/overlap cause.
