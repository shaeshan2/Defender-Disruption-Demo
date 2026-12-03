# Exploratory simulation summary

These are synthetic simulation outputs, not real-world defense estimates.

| Evidence | Blue | No Red: Blue loss | Scripted provocation: Blue loss | Learned provocation: Blue loss | Learned − scripted | Genuine attack containment |
|---|---|---:|---:|---:|---:|---:|
| low | gather | 8.14% | 51.91% | 27.23% | -24.68 pp | 100.00% |
| low | immediate | 11.45% | 59.54% | 37.15% | -22.39 pp | 90.00% |
| low | staged | 10.94% | 50.13% | 28.75% | -21.37 pp | 80.00% |
| medium | gather | 0.51% | 35.11% | 11.20% | -23.92 pp | 100.00% |
| medium | immediate | 1.53% | 50.64% | 21.37% | -29.26 pp | 100.00% |
| medium | staged | 4.58% | 42.75% | 28.75% | -13.99 pp | 80.00% |
| high | gather | 0.00% | 6.11% | 0.00% | -6.11 pp | 100.00% |
| high | immediate | 0.00% | 36.90% | 16.79% | -20.10 pp | 100.00% |
| high | staged | 0.00% | 37.66% | 22.14% | -15.52 pp | 70.00% |

Blue loss = Blue-only failed requests / attempted legitimate requests. Overlapping Blue and Red failures remain separate. Learned loss is first computed within each independent Red training run, then averaged across runs.
Genuine containment = fraction of scripted genuine-attack episodes with no compromise; it is not computed on no-attack episodes.

Calibration metadata: provided. Check policy matching and threshold gaps before comparing defenders. The CSV records the development containment gap where available.
No confidence intervals or significance tests are calculated. The table is descriptive, and few training seeds can make learned-policy averages unstable.
