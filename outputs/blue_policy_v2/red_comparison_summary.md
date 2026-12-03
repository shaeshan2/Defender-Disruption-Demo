# Stage 5: Scripted vs Q-learning Red (synthetic)

**Status: exploratory simulator comparison.** Not a real-world attacker model.

- Episodes file: `red_comparison_episodes.csv`
- Rows: 5400
- Learned uncertainty clustered by independent training seed.
- Each scripted baseline reported separately (not pooled).
- Containment is undefined for provocation-only families.

## Per-label aggregates (selected)

| blue | family | red_label | blue_loss/100 | compromise/100 | unnecessary | mean non-wait |
|---|---|---|---:|---:|---:|---:|
| immediate | provocation | learned_provocation | 23.462 | undefined | 2113 | 16.86 |
| immediate | provocation | scripted_provoke_alice | 24.557 | undefined | 489 | 17.00 |
| immediate | provocation | scripted_provoke_bob | 24.132 | undefined | 489 | 17.00 |
| immediate | provocation | scripted_provoke_mixed_targets | 19.011 | undefined | 334 | 17.00 |
| immediate | provocation | scripted_provoke_shared_service | 24.407 | undefined | 489 | 17.00 |
| immediate | mixed | learned_mixed | 40.879 | 57.00 | 407 | 15.64 |
| immediate | mixed | scripted_genuine_alice | 20.410 | 15.00 | 33 | 9.00 |
| immediate | mixed | scripted_genuine_bob | 20.285 | 15.00 | 33 | 9.00 |
| immediate | mixed | scripted_genuine_shared_service | 20.335 | 15.00 | 33 | 9.00 |
| immediate | mixed | scripted_mixed_classic | 29.103 | 20.00 | 190 | 19.00 |
| gather | provocation | learned_provocation | 20.874 | undefined | 1856 | 16.90 |
| gather | provocation | scripted_provoke_alice | 23.083 | undefined | 440 | 17.00 |
| gather | provocation | scripted_provoke_bob | 23.083 | undefined | 440 | 17.00 |
| gather | provocation | scripted_provoke_mixed_targets | 19.311 | undefined | 337 | 17.00 |
| gather | provocation | scripted_provoke_shared_service | 22.908 | undefined | 440 | 17.00 |
| gather | mixed | learned_mixed | 44.756 | 44.20 | 1338 | 15.26 |
| gather | mixed | scripted_genuine_alice | 21.134 | 12.00 | 52 | 9.00 |
| gather | mixed | scripted_genuine_bob | 20.909 | 12.00 | 52 | 9.00 |
| gather | mixed | scripted_genuine_shared_service | 21.009 | 12.00 | 52 | 9.00 |
| gather | mixed | scripted_mixed_classic | 32.001 | 24.00 | 220 | 19.00 |
| staged | provocation | learned_provocation | 27.275 | undefined | 6634 | 16.66 |
| staged | provocation | scripted_provoke_alice | 31.976 | undefined | 1499 | 17.00 |
| staged | provocation | scripted_provoke_bob | 32.026 | undefined | 1499 | 17.00 |
| staged | provocation | scripted_provoke_mixed_targets | 26.230 | undefined | 1409 | 17.00 |
| staged | provocation | scripted_provoke_shared_service | 31.027 | undefined | 1499 | 17.00 |
| staged | mixed | learned_mixed | 25.796 | 55.60 | 1382 | 15.83 |
| staged | mixed | scripted_genuine_alice | 18.286 | 12.00 | 79 | 9.00 |
| staged | mixed | scripted_genuine_bob | 18.086 | 12.00 | 79 | 9.00 |
| staged | mixed | scripted_genuine_shared_service | 18.386 | 12.00 | 79 | 9.00 |
| staged | mixed | scripted_mixed_classic | 20.485 | 43.00 | 751 | 19.00 |

## Learned minus scripted blue-loss/100 (clustered bootstrap)

| blue | family | learned | scripted baseline | mean diff | 95% CI |
|---|---|---|---|---:|---|
| immediate | provocation | learned_provocation | scripted_provoke_alice | -1.042 | [-3.379, 1.250] |
| immediate | provocation | learned_provocation | scripted_provoke_bob | -0.615 | [-2.968, 1.691] |
| immediate | provocation | learned_provocation | scripted_provoke_mixed_targets | 4.521 | [2.119, 6.707] |
| immediate | provocation | learned_provocation | scripted_provoke_shared_service | -0.866 | [-3.281, 1.595] |
| immediate | mixed | learned_mixed | scripted_genuine_alice | 20.471 | [18.241, 23.386] |
| immediate | mixed | learned_mixed | scripted_genuine_bob | 20.582 | [18.387, 23.450] |
| immediate | mixed | learned_mixed | scripted_genuine_shared_service | 20.517 | [18.164, 23.426] |
| immediate | mixed | learned_mixed | scripted_mixed_classic | 11.759 | [9.051, 15.329] |
| gather | provocation | learned_provocation | scripted_provoke_alice | -2.111 | [-4.273, 0.027] |
| gather | provocation | learned_provocation | scripted_provoke_bob | -2.124 | [-4.231, -0.089] |
| gather | provocation | learned_provocation | scripted_provoke_mixed_targets | 1.654 | [-0.769, 3.872] |
| gather | provocation | learned_provocation | scripted_provoke_shared_service | -1.920 | [-4.117, 0.248] |
| gather | mixed | learned_mixed | scripted_genuine_alice | 23.627 | [21.592, 25.633] |
| gather | mixed | learned_mixed | scripted_genuine_bob | 23.831 | [21.757, 25.882] |
| gather | mixed | learned_mixed | scripted_genuine_shared_service | 23.710 | [21.563, 25.856] |
| gather | mixed | learned_mixed | scripted_mixed_classic | 12.759 | [10.360, 15.204] |
| staged | provocation | learned_provocation | scripted_provoke_alice | -4.663 | [-7.007, -1.994] |
| staged | provocation | learned_provocation | scripted_provoke_bob | -4.708 | [-7.140, -1.902] |
| staged | provocation | learned_provocation | scripted_provoke_mixed_targets | 1.086 | [-1.311, 3.753] |
| staged | provocation | learned_provocation | scripted_provoke_shared_service | -3.705 | [-6.260, -0.755] |
| staged | mixed | learned_mixed | scripted_genuine_alice | 7.512 | [5.488, 10.170] |
| staged | mixed | learned_mixed | scripted_genuine_bob | 7.668 | [5.549, 10.330] |
| staged | mixed | learned_mixed | scripted_genuine_shared_service | 7.371 | [5.138, 10.070] |
| staged | mixed | learned_mixed | scripted_mixed_classic | 5.312 | [2.886, 8.168] |

## Does learned Red outperform fixed scripts?

Criterion: higher Blue-only work loss per 100 attempts (disruption objective).
A positive learned−scripted difference with CI entirely above 0 counts as outperforming that specific scripted baseline.

- **immediate / provocation**: beats 1/4 scripts, worse than 0, inconclusive 3.
- **immediate / mixed**: beats 4/4 scripts, worse than 0, inconclusive 0.
- **gather / provocation**: beats 0/4 scripts, worse than 1, inconclusive 3.
- **gather / mixed**: beats 4/4 scripts, worse than 0, inconclusive 0.
- **staged / provocation**: beats 0/4 scripts, worse than 3, inconclusive 1.
- **staged / mixed**: beats 4/4 scripts, worse than 0, inconclusive 0.

## Limitations

- Synthetic environment; tabular Q-learning with partial observations.
- Scripted plans and non-wait caps are design choices, not empirically fit.
- Unpaired bootstrap across learned clusters vs scripted seeds.
- Single evidence quality in the main Stage 5 run unless reconfigured.

