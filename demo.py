"""A readable one-episode demonstration for a research methods meeting."""
import argparse
from agents import ScriptedRed
from experiment import run_episode, train_red


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--blue', choices=('immediate', 'gather', 'staged'), default='staged')
    parser.add_argument('--red', choices=('scripted', 'scripted-provocation',
                                          'learned', 'learned-provocation'),
                        default='scripted')
    parser.add_argument('--quality', choices=('low', 'medium', 'high'), default='medium')
    parser.add_argument('--train-episodes', type=int, default=250)
    parser.add_argument('--seed', type=int, default=1234)
    args = parser.parse_args()
    if args.red.startswith('learned'):
        red = train_red(args.blue, 5, episodes=args.train_episodes,
                        quality=args.quality,
                        action_mode=('provocation_only' if args.red == 'learned-provocation'
                                     else 'mixed'))
    else:
        red = ScriptedRed('provocation' if args.red == 'scripted-provocation'
                          else 'mixed')
    summary, trace = run_episode(args.blue, red, args.seed, args.quality)
    print(f'\nDEMONSTRATION ONLY — Blue={args.blue}, Red={args.red}, evidence={args.quality}')
    print('t   red activity       alert_kind      evidence(sev,cor)  Blue response       visible to Red')
    print('-' * 104)
    for x in trace:
        print(f"{x['t']:02d}  {x['red_kind']:<8} {x['red_target']:<13} "
              f"{x['alert_kind']:<14} "
              f"{x['severity']:.2f},{x['corroboration']:.2f}         "
              f"{x['blue_kind']:<9} {x['blue_target']:<13} "
              f"{x['red_visible_consequence']}")
    print('\nSimulation-only episode summary (NOT study results):')
    for k, v in summary.items():
        print(f'  {k}: {v}')
    if args.red.startswith('learned'):
        print('Q-table:', red.qtable_stats())


if __name__ == '__main__':
    main()
