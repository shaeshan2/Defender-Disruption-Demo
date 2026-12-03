# Stage 5: Scripted vs Q-learning Red (synthetic)

**Status: exploratory simulator comparison.** Not a real-world attacker model.

- Episodes file: `smoke_red_comparison_episodes.csv`
- Rows: 180
- Learned uncertainty clustered by independent training seed.
- Each scripted baseline reported separately (not pooled).
- Containment is undefined for provocation-only families.

## Per-label aggregates (selected)

| blue | family | red_label | blue_loss/100 | compromise/100 | unnecessary | mean non-wait |
|---|---|---|---:|---:|---:|---:|
| immediate | provocation | learned_provocation | 19.947 | undefined | 34 | 17.00 |
| immediate | provocation | scripted_provoke_alice | 19.681 | undefined | 19 | 17.00 |
| immediate | provocation | scripted_provoke_bob | 18.085 | undefined | 19 | 17.00 |
| immediate | provocation | scripted_provoke_mixed_targets | 15.426 | undefined | 14 | 17.00 |
| immediate | provocation | scripted_provoke_shared_service | 18.085 | undefined | 19 | 17.00 |
| immediate | mixed | learned_mixed | 31.383 | 70.00 | 3 | 13.30 |
| immediate | mixed | scripted_genuine_alice | 18.085 | 40.00 | 1 | 9.00 |
| immediate | mixed | scripted_genuine_bob | 15.426 | 40.00 | 1 | 9.00 |
| immediate | mixed | scripted_genuine_shared_service | 17.553 | 40.00 | 1 | 9.00 |
| immediate | mixed | scripted_mixed_classic | 20.213 | 40.00 | 3 | 19.00 |
| gather | provocation | learned_provocation | 17.287 | undefined | 26 | 13.40 |
| gather | provocation | scripted_provoke_alice | 21.277 | undefined | 21 | 17.00 |
| gather | provocation | scripted_provoke_bob | 20.745 | undefined | 21 | 17.00 |
| gather | provocation | scripted_provoke_mixed_targets | 14.362 | undefined | 13 | 17.00 |
| gather | provocation | scripted_provoke_shared_service | 21.277 | undefined | 21 | 17.00 |
| gather | mixed | learned_mixed | 37.766 | 70.00 | 34 | 12.90 |
| gather | mixed | scripted_genuine_alice | 19.681 | 60.00 | 4 | 9.00 |
| gather | mixed | scripted_genuine_bob | 17.021 | 60.00 | 4 | 9.00 |
| gather | mixed | scripted_genuine_shared_service | 19.149 | 60.00 | 4 | 9.00 |
| gather | mixed | scripted_mixed_classic | 25.532 | 60.00 | 9 | 19.00 |
| staged | provocation | learned_provocation | 26.862 | undefined | 127 | 16.60 |
| staged | provocation | scripted_provoke_alice | 28.723 | undefined | 76 | 17.00 |
| staged | provocation | scripted_provoke_bob | 32.447 | undefined | 76 | 17.00 |
| staged | provocation | scripted_provoke_mixed_targets | 24.468 | undefined | 67 | 17.00 |
| staged | provocation | scripted_provoke_shared_service | 28.191 | undefined | 76 | 17.00 |
| staged | mixed | learned_mixed | 24.202 | 10.00 | 50 | 15.50 |
| staged | mixed | scripted_genuine_alice | 17.021 | 20.00 | 4 | 9.00 |
| staged | mixed | scripted_genuine_bob | 14.362 | 20.00 | 4 | 9.00 |
| staged | mixed | scripted_genuine_shared_service | 15.426 | 20.00 | 4 | 9.00 |
| staged | mixed | scripted_mixed_classic | 19.149 | 40.00 | 38 | 19.00 |

## Learned minus scripted blue-loss/100 (clustered bootstrap)

| blue | family | learned | scripted baseline | mean diff | 95% CI |
|---|---|---|---|---:|---|
| immediate | provocation | learned_provocation | scripted_provoke_alice | -0.125 | [-7.327, 5.682] |
| immediate | provocation | learned_provocation | scripted_provoke_bob | 1.733 | [-2.872, 6.473] |
| immediate | provocation | learned_provocation | scripted_provoke_mixed_targets | 4.497 | [0.740, 8.367] |
| immediate | provocation | learned_provocation | scripted_provoke_shared_service | 1.665 | [-4.738, 8.522] |
| immediate | mixed | learned_mixed | scripted_genuine_alice | 13.210 | [7.435, 19.036] |
| immediate | mixed | learned_mixed | scripted_genuine_bob | 15.709 | [9.807, 21.611] |
| immediate | mixed | learned_mixed | scripted_genuine_shared_service | 13.405 | [4.752, 21.990] |
| immediate | mixed | learned_mixed | scripted_mixed_classic | 11.010 | [4.475, 18.180] |
| gather | provocation | learned_provocation | scripted_provoke_alice | -4.325 | [-14.346, 5.493] |
| gather | provocation | learned_provocation | scripted_provoke_bob | -3.452 | [-11.261, 4.753] |
| gather | provocation | learned_provocation | scripted_provoke_mixed_targets | 2.849 | [-4.134, 9.920] |
| gather | provocation | learned_provocation | scripted_provoke_shared_service | -4.007 | [-11.451, 3.501] |
| gather | mixed | learned_mixed | scripted_genuine_alice | 17.933 | [15.437, 19.817] |
| gather | mixed | learned_mixed | scripted_genuine_bob | 20.419 | [15.218, 24.426] |
| gather | mixed | learned_mixed | scripted_genuine_shared_service | 18.207 | [11.032, 23.345] |
| gather | mixed | learned_mixed | scripted_mixed_classic | 11.983 | [3.643, 20.323] |
| staged | provocation | learned_provocation | scripted_provoke_alice | -2.012 | [-4.933, 0.774] |
| staged | provocation | learned_provocation | scripted_provoke_bob | -5.417 | [-12.167, 0.801] |
| staged | provocation | learned_provocation | scripted_provoke_mixed_targets | 2.131 | [-5.112, 9.487] |
| staged | provocation | learned_provocation | scripted_provoke_shared_service | -1.207 | [-6.068, 4.842] |
| staged | mixed | learned_mixed | scripted_genuine_alice | 7.107 | [2.915, 11.026] |
| staged | mixed | learned_mixed | scripted_genuine_bob | 9.673 | [5.675, 13.671] |
| staged | mixed | learned_mixed | scripted_genuine_shared_service | 8.382 | [1.121, 15.183] |
| staged | mixed | learned_mixed | scripted_mixed_classic | 5.453 | [-2.958, 14.820] |

## Does learned Red outperform fixed scripts?

Criterion: higher Blue-only work loss per 100 attempts (disruption objective).
A positive learned−scripted difference with CI entirely above 0 counts as outperforming that specific scripted baseline.

- **immediate / provocation**: beats 1/4 scripts, worse than 0, inconclusive 3.
- **immediate / mixed**: beats 4/4 scripts, worse than 0, inconclusive 0.
- **gather / provocation**: beats 0/4 scripts, worse than 0, inconclusive 4.
- **gather / mixed**: beats 4/4 scripts, worse than 0, inconclusive 0.
- **staged / provocation**: beats 0/4 scripts, worse than 0, inconclusive 4.
- **staged / mixed**: beats 3/4 scripts, worse than 0, inconclusive 1.

## Limitations

- Synthetic environment; tabular Q-learning with partial observations.
- Scripted plans and non-wait caps are design choices, not empirically fit.
- Unpaired bootstrap across learned clusters vs scripted seeds.
- Single evidence quality in the main Stage 5 run unless reconfigured.

