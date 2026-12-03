"""Tune Blue solely on held-out-from-evaluation development genuine attacks.

The grid is pedagogical, not guaranteed to achieve matched containment.
Calibration is frozen before training adaptive Red or running evaluation.
"""
import argparse
import json
from pathlib import Path
from agents import ScriptedRed
from experiment import evaluate


def candidates(policy: str):
    for threshold in [0.40, 0.46, 0.52, 0.58, 0.64, 0.70, 0.76, 0.82]:
        if policy == 'immediate':
            yield {'threshold': threshold}
        elif policy == 'gather':
            yield {'low': max(0, threshold - 0.18),
                   'high': min(1.0, threshold + 0.19),
                   'secondary_threshold': min(1.0, threshold + 0.02)}
        elif policy == 'staged':
            for repeat_count in (0, 1, 2):
                yield {'low': max(0, threshold - 0.16),
                       'high': min(1.0, threshold + 0.13),
                       'repetition_required': repeat_count}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--target-containment', type=float, default=0.85)
    parser.add_argument('--development-episodes', type=int, default=80)
    parser.add_argument('--out', default='configs/blue_calibration.json')
    args = parser.parse_args()
    results = {}
    for policy in ('immediate', 'gather', 'staged'):
        ranking = []
        for kwargs in candidates(policy):
            attack_rows = evaluate(policy, ScriptedRed('genuine'),
                                   seeds=range(20_000, 20_000 + args.development_episodes),
                                   quality='medium', blue_kwargs=kwargs)
            containment = sum(row['containment_given_attack'] for row in attack_rows) / len(attack_rows)
            no_red_rows = evaluate(policy, ScriptedRed('no_red'),
                                   seeds=range(20_000, 20_000 + args.development_episodes),
                                   quality='medium', blue_kwargs=kwargs)
            benign_loss = sum(row['weighted_blue_loss'] for row in no_red_rows) / len(no_red_rows)
            ranking.append((abs(containment-args.target_containment), benign_loss, kwargs, containment))
        distance, benign_loss, kwargs, containment = min(ranking, key=lambda x: (x[0], x[1]))
        results[policy] = {'parameters': kwargs, 'development_containment': round(containment,4),
                           'development_benign_loss': round(benign_loss,4),
                           'distance_from_target': round(distance,4)}
        print(f'{policy:9} baseline containment={containment:.3f} '
              f'(target={args.target_containment:.3f}, distance={distance:.3f}), '
              f'benign loss={benign_loss:.3f}; params={kwargs}')
    output = Path(args.out)
    output.parent.mkdir(exist_ok=True, parents=True)
    output.write_text(json.dumps({'calibration_quality':'medium',
                                  'target_containment':args.target_containment,
                                  'development_seed_range':[20_000,20_000+args.development_episodes-1],
                                  'policies':results}, indent=2), encoding='utf-8')
    print(f'Wrote {output}. WARNING: not containment-matched if distances are large.')


if __name__ == '__main__':
    main()
