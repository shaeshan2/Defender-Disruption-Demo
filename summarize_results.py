"""Turn per-episode pilot CSV rows into a readable, descriptive comparison.

No inferential claims or confidence intervals are produced by this script.
The learned Red column averages evaluation rates within each independent
training seed, then averages those training-seed rates.
"""
import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path
import statistics


SCENARIOS = ('no_red', 'provocation', 'adaptive_provocation', 'genuine')
HEADERS = ('quality', 'blue', 'criticality', 'no_red_blue_loss_pct',
           'scripted_blue_loss_pct', 'learned_blue_loss_pct',
           'learned_minus_scripted_pp', 'genuine_containment_pct',
           'learned_training_seeds', 'evaluation_episodes_per_seed',
           'genuine_attack_episodes', 'calibration_gap_pp')


def work_loss_rate(rows):
    requests = sum(int(row['attempted_work']) for row in rows)
    if not requests:
        raise ValueError('A group has no attempted legitimate work')
    return 100 * sum(int(row['blue_lost_work']) for row in rows) / requests


def summarize(rows, calibration=None):
    grouped = defaultdict(lambda: defaultdict(list))
    for row in rows:
        if row['scenario'] in SCENARIOS:
            key = (row['quality'], row['blue'], row['criticality'])
            grouped[key][row['scenario']].append(row)

    result = []
    for (quality, blue, criticality), scenarios in sorted(grouped.items(),
            key=lambda item: (('low', 'medium', 'high').index(item[0][0]),
                              ('immediate', 'gather', 'staged').index(item[0][1]))):
        missing = [scenario for scenario in SCENARIOS if not scenarios[scenario]]
        if missing:
            raise ValueError(f'Missing {missing} for {quality}/{blue}/{criticality}')
        scripted = work_loss_rate(scenarios['provocation'])
        per_training_seed = defaultdict(list)
        for row in scenarios['adaptive_provocation']:
            per_training_seed[row['training_seed']].append(row)
        learned = statistics.mean(work_loss_rate(group) for group in per_training_seed.values())
        eval_counts = {len(group) for group in per_training_seed.values()}
        if len(eval_counts) != 1:
            raise ValueError(f'Unequal evaluation episodes per Red training seed: {blue}/{quality}')

        attacks = scenarios['genuine']
        if any(int(row['attack_attempts']) == 0 for row in attacks):
            raise ValueError('Genuine-attack group contains a no-attack episode')
        containment = 100 * statistics.mean(int(row['containment_given_attack'])
                                             for row in attacks)
        gap = ''
        if calibration and quality == calibration.get('calibration_quality'):
            policy = calibration['policies'].get(blue)
            if policy:
                gap = 100 * float(policy['distance_from_target'])
        result.append(dict(zip(HEADERS, (
            quality, blue, criticality,
            round(work_loss_rate(scenarios['no_red']), 2),
            round(scripted, 2), round(learned, 2), round(learned - scripted, 2),
            round(containment, 2), len(per_training_seed),
            eval_counts.pop(), len(attacks),
            round(gap, 2) if gap != '' else '',
        ))))
    if not result:
        raise ValueError('No supported scenario rows found')
    return result


def write_summary(rows, output, calibrated=False):
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=HEADERS)
        writer.writeheader()
        writer.writerows(rows)

    markdown = output.with_suffix('.md')
    lines = [
        '# Exploratory simulation summary', '',
        'These are synthetic simulation outputs, not real-world defense estimates.',
        '',
        '| Evidence | Blue | No Red: Blue loss | Scripted provocation: Blue loss | '
        'Learned provocation: Blue loss | Learned − scripted | Genuine attack containment |',
        '|---|---|---:|---:|---:|---:|---:|',
    ]
    for row in rows:
        lines.append('| {quality} | {blue} | {no_red_blue_loss_pct:.2f}% | '
                     '{scripted_blue_loss_pct:.2f}% | {learned_blue_loss_pct:.2f}% | '
                     '{learned_minus_scripted_pp:+.2f} pp | {genuine_containment_pct:.2f}% |'
                     .format(**row))
    lines += [
        '',
        'Blue loss = Blue-only failed requests / attempted legitimate requests. '
        'Overlapping Blue and Red failures remain separate. Learned loss is first '
        'computed within each independent Red training run, then averaged across runs.',
        'Genuine containment = fraction of scripted genuine-attack episodes with '
        'no compromise; it is not computed on no-attack episodes.',
        '',
        f'Calibration metadata: {"provided" if calibrated else "not supplied"}. '
        'Check policy matching and threshold gaps before comparing defenders. '
        'The CSV records the development containment gap where available.',
        'No confidence intervals or significance tests are calculated. The table '
        'is descriptive, and few training seeds can make learned-policy averages unstable.',
        '',
    ]
    markdown.write_text('\n'.join(lines), encoding='utf-8')
    return markdown


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input', default='outputs/pilot_episodes.csv')
    p.add_argument('--out', default='outputs/results_summary.csv')
    p.add_argument('--calibration', help='Calibration JSON used for the original runs')
    args = p.parse_args()
    with Path(args.input).open(newline='', encoding='utf-8') as f:
        episode_rows = list(csv.DictReader(f))
    calibration = (json.loads(Path(args.calibration).read_text(encoding='utf-8'))
                   if args.calibration else None)
    result = summarize(episode_rows, calibration)
    markdown = write_summary(result, args.out, calibrated=bool(calibration))
    print(f'Wrote {args.out} and {markdown} ({len(result)} strategy/quality rows).')
    if min(row['learned_training_seeds'] for row in result) < 5:
        print('Caution: fewer than five independent Red training seeds in at least one row.')
    if not calibration:
        print('Caution: no calibration metadata supplied; policy matching is unknown.')
    else:
        for row in result:
            if row['calibration_gap_pp'] != '' and row['calibration_gap_pp'] > 5:
                print(f'Caution: {row["blue"]} development containment misses target '
                      f'by {row["calibration_gap_pp"]:.2f} percentage points.')
    print('Descriptive synthetic outputs only; no paper conclusions from a pilot.')


if __name__ == '__main__':
    main()
