"""Export three researcher-facing episode recordings for a local browser replay.

These files expose simulation ground truth for explanation. They are never
passed back to Red or Blue as observations during the episode.
"""
import argparse
import json
from pathlib import Path

from agents import ScriptedRed
from experiment import run_episode, train_red
from policies import BLUE_POLICIES


def export_comparison(*, red_mode: str, quality: str, seed: int,
                      training_seed: int = 7, train_episodes: int = 250,
                      calibration: dict | None = None) -> dict:
    if red_mode not in ('scripted-provocation', 'scripted-genuine',
                        'learned-provocation'):
        raise ValueError(f'Unsupported replay Red mode: {red_mode}')
    if quality not in ('low', 'medium', 'high'):
        raise ValueError(f'Unknown evidence quality: {quality}')

    runs = {}
    for blue_name in BLUE_POLICIES:
        kwargs = (calibration or {}).get(blue_name, {})
        if red_mode == 'learned-provocation':
            red = train_red(blue_name, training_seed=training_seed,
                            episodes=train_episodes, quality=quality,
                            action_mode='provocation_only', blue_kwargs=kwargs)
        else:
            scenario = 'provocation' if red_mode == 'scripted-provocation' else 'genuine'
            red = ScriptedRed(scenario)
        metrics, turns = run_episode(blue_name, red, seed, quality=quality,
                                     blue_kwargs=kwargs)
        runs[blue_name] = {'policy_parameters': kwargs, 'metrics': metrics,
                           'turns': turns}

    return {
        'schema_version': 1,
        'kind': 'synthetic_researcher_replay',
        'metadata': {
            'red_mode': red_mode, 'quality': quality, 'evaluation_seed': seed,
            'training_seed': training_seed if red_mode == 'learned-provocation' else None,
            'training_episodes': train_episodes if red_mode == 'learned-provocation' else None,
            'comparison_note': (
                'Each Red policy learned separately; same evaluation seed does not imply '
                'the same Red action sequence.' if red_mode == 'learned-provocation' else
                'The scripted Red action sequence is the same in each policy run.'
            ),
        },
        'runs': runs,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--red', choices=('scripted-provocation', 'scripted-genuine',
                                     'learned-provocation'), default='scripted-provocation')
    p.add_argument('--quality', choices=('low', 'medium', 'high'), default='low')
    p.add_argument('--seed', type=int, default=1234)
    p.add_argument('--training-seed', type=int, default=7)
    p.add_argument('--train-episodes', type=int, default=250)
    p.add_argument('--calibration', help='Optional frozen Blue calibration JSON')
    p.add_argument('--out', default='viewer/replay.json')
    args = p.parse_args()
    calibration = None
    if args.calibration:
        data = json.loads(Path(args.calibration).read_text(encoding='utf-8'))
        calibration = {name: item['parameters'] for name, item in data['policies'].items()}
    comparison = export_comparison(red_mode=args.red, quality=args.quality,
                                   seed=args.seed, training_seed=args.training_seed,
                                   train_episodes=args.train_episodes,
                                   calibration=calibration)
    path = Path(args.out)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(comparison, indent=2) + '\n', encoding='utf-8')
    print(f'Wrote {path}: {args.red}, {args.quality} evidence, seed {args.seed}.')
    print(comparison['metadata']['comparison_note'])
    print('Researcher-facing synthetic replay; one episode is not a study result.')


if __name__ == '__main__':
    main()
