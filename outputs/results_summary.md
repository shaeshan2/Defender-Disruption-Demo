# Exploratory simulation summary

These are synthetic simulation outputs, not real-world defense estimates.

| Evidence | Blue | No Red: Blue loss | Scripted provocation: Blue loss | Learned provocation: Blue loss | Learned − scripted | Genuine attack containment |
|---|---|---:|---:|---:|---:|---:|
| low | immediate | 9.46% | 57.62% | 39.19% | -18.43 pp | 84.00% |
| low | gather | 14.16% | 55.30% | 38.76% | -16.54 pp | 82.00% |
| low | staged | 26.88% | 63.18% | 41.37% | -21.80 pp | 89.00% |
| medium | immediate | 2.27% | 50.66% | 30.95% | -19.70 pp | 88.00% |
| medium | gather | 4.54% | 43.99% | 26.34% | -17.65 pp | 83.00% |
| medium | staged | 21.71% | 65.07% | 40.43% | -24.63 pp | 92.00% |
| high | immediate | 0.05% | 32.94% | 17.04% | -15.90 pp | 92.00% |
| high | gather | 0.10% | 14.87% | 7.15% | -7.71 pp | 89.00% |
| high | staged | 17.19% | 67.52% | 41.21% | -26.30 pp | 93.00% |

Blue loss = Blue-only failed requests / attempted legitimate requests. Overlapping Blue and Red failures remain separate. Learned loss is first computed within each independent Red training run, then averaged across runs.
Genuine containment = fraction of scripted genuine-attack episodes with no compromise; it is not computed on no-attack episodes.

Calibration metadata: provided. Check policy matching and threshold gaps before comparing defenders. The CSV records the development containment gap where available.
No confidence intervals or significance tests are calculated. The table is descriptive, and few training seeds can make learned-policy averages unstable.
