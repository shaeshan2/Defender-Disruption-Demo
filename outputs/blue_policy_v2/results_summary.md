# Blue policy v2 evaluation summary

**Status: synthetic simulator evaluation.** Not a real-enterprise effectiveness estimate. Thresholds were frozen on development seeds only.

- Source revision: `074997055e30670db515e086eb7e4d7613e7356b`
- Episode rows: 28500 (expected 28500)
- Calibration target containment: 0.85
- Calibration quality: medium

## Calibration gaps (development, fractional distance from target)

- **immediate**: development containment=0.875, |gap|=0.025
- **gather**: development containment=0.875, |gap|=0.025
- **staged**: development containment=0.8375, |gap|=0.0125

## Observed evaluation containment gaps from best policy (fraction)

- **immediate**: 0.012667
- **gather**: 0.0
- **staged**: 0.035333

## Headline rankings (synthetic)

- Best for preserving work under misleading alerts: **gather**
- Best for genuine-attack containment: **gather**
- Best for overall successful legitimate work: **gather**

## Illustrative decision-rule recommendation

Among policies whose genuine-attack containment is within TOLERANCE of the best observed containment (fractional gap), choose the lowest blue-only work loss per 100 attempts under misleading-alert provocation. Labelled illustrative only.

Default TOLERANCE=0.05 (proposed design assumption, not validated) → **gather**

### Sensitivity to TOLERANCE

- tolerance=0.0: eligible=['gather'], recommended=gather
- tolerance=0.02: eligible=['immediate', 'gather'], recommended=gather
- tolerance=0.05: eligible=['immediate', 'gather', 'staged'], recommended=gather
- tolerance=0.1: eligible=['immediate', 'gather', 'staged'], recommended=gather

## Pareto front (maximize genuine containment, minimize provocation blue loss)

- **gather**: containment=87.6, provocation blue-loss/100=19.74599687073471

## Case × Blue aggregates (selected columns)

| case | blue | blue_loss/100 | containment/100 attack eps | success rate % | unnecessary |
|---|---|---:|---:|---:|---:|
| quiet_work | immediate | 0.00 | undefined | 100.00 | 0 |
| quiet_work | gather | 0.00 | undefined | 100.00 | 0 |
| quiet_work | staged | 0.00 | undefined | 100.00 | 0 |
| provocation | immediate | 23.18 | undefined | 76.82 | 20937 |
| provocation | gather | 19.75 | undefined | 80.25 | 17340 |
| provocation | staged | 31.56 | undefined | 68.44 | 67542 |
| genuine | immediate | 20.86 | 86.33 | 78.51 | 1932 |
| genuine | gather | 21.33 | 87.60 | 78.21 | 2829 |
| genuine | staged | 18.47 | 84.07 | 80.82 | 3636 |

## Limitations

- Synthetic environment with unvalidated telemetry noise and thresholds.
- Scripted Red only; no adaptive attacker in this Stage 4 matrix.
- LOCAL/SHARED mix is a synthetic 50/50 assumption.
- Bootstrap CIs describe simulator uncertainty under paired seeds, not real-world transportability.
- Policies may not be containment-matched; gaps are reported explicitly.

