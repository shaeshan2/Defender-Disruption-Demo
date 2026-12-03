"""Explicit pilot matrix: train Red separately against frozen Blue policies.

Pilot outputs are simulator outputs, not published/reliable scientific results.
Use --calibration only after it was frozen on separate development seeds.
"""
import argparse
import json
from pathlib import Path
from agents import ScriptedRed
from experiment import train_red, evaluate, save_csv, compact_mean
from policies import BLUE_POLICIES


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--train-episodes', type=int, default=200)
    p.add_argument('--evaluation-episodes', type=int, default=50)
    p.add_argument('--training-seeds', type=int, default=2)
    p.add_argument('--calibration', default=None, help='frozen calibration JSON, optional')
    p.add_argument('--out', default='outputs/pilot_episodes.csv')
    args = p.parse_args()
    calibration = {}
    if args.calibration is not None:
        parsed = json.loads(Path(args.calibration).read_text(encoding='utf-8'))
        calibration = {k:v['parameters'] for k,v in parsed['policies'].items()}
    rows = []
    for policy in BLUE_POLICIES:
        kwargs = calibration.get(policy)
        for quality in ('high', 'medium', 'low'):
            eval_seeds = range(50_000, 50_000 + args.evaluation_episodes)
            for train_idx in range(args.training_seeds):
                for objective in ('disruption','conventional'):
                    agent = train_red(policy, training_seed=7 + train_idx,
                                      episodes=args.train_episodes,
                                      quality=quality, reward_mode=objective,
                                      blue_kwargs=kwargs)
                    group = evaluate(policy, agent, seeds=eval_seeds,
                                     quality=quality, blue_kwargs=kwargs)
                    for row in group:
                        row['red'] = f'QLearningRed_{objective}'
                        row['training_seed'] = train_idx
                        row['scenario'] = 'adaptive_mixed'
                    rows.extend(group)
                    print(f'{policy:9} quality={quality:6} Red={objective:12} '
                          f'seed={train_idx} blue_loss={compact_mean(group,"weighted_blue_loss"):.2f} '
                          f'compromise={compact_mean(group,"any_compromise"):.2f}')
                # This isolates defender-induced disruption: Red can learn
                # to probe or provoke, but cannot make a genuine attack.
                provocation_agent = train_red(
                    policy, training_seed=7 + train_idx,
                    episodes=args.train_episodes, quality=quality,
                    action_mode='provocation_only', blue_kwargs=kwargs,
                )
                group = evaluate(policy, provocation_agent, seeds=eval_seeds,
                                 quality=quality, blue_kwargs=kwargs)
                for row in group:
                    row['red'] = 'QLearningRed_provocation'
                    row['training_seed'] = train_idx
                    row['scenario'] = 'adaptive_provocation'
                rows.extend(group)
                print(f'{policy:9} quality={quality:6} Red=provocation  '
                      f'seed={train_idx} blue_loss={compact_mean(group,"weighted_blue_loss"):.2f} '
                      f'compromise={compact_mean(group,"any_compromise"):.2f}')
            for scenario in ('no_red', 'provocation', 'genuine', 'mixed'):
                group = evaluate(policy, ScriptedRed(scenario), seeds=eval_seeds,
                                 quality=quality, blue_kwargs=kwargs)
                for row in group:
                    row['red'] = f'ScriptedRed_{scenario}'
                    row['training_seed'] = 'not_applicable'
                    row['scenario'] = scenario
                rows.extend(group)
    save_csv(rows, args.out)
    print(f'\nPilot CSV written: {args.out} ({len(rows)} rows).')
    print('These are uncalibrated or development-calibrated SIMULATOR outputs, not study conclusions.')
    print('Never compute containment rates on episodes with zero genuine attack attempts.')


if __name__ == '__main__':
    main()
