"""Stage 3 fairness, seed separation, and frozen-threshold checks."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from agents import TargetedScriptedRed
from blue_policy_protocol import (
    CALIBRATION_QUALITY,
    CASE_GENUINE,
    CASE_PROVOCATION,
    CASE_QUIET,
    DEV_SEED_START,
    EVAL_SEED_START,
    RED_TRAIN_SEED_FLOOR,
    assert_disjoint_seed_domains,
    development_seeds,
    ensure_safe_out_dir,
    evaluation_seeds,
    load_frozen_calibration,
    matched_new_alert_evidence,
    run_matched_blue_episode,
    write_json,
)
from calibrate_blue_policy_v2 import calibrate_policies
from experiment import run_episode
from policies import BLUE_POLICIES


class SeedDomainSeparation(unittest.TestCase):
    def test_development_and_evaluation_seeds_are_disjoint(self):
        dev = development_seeds(40)
        ev = evaluation_seeds(50)
        assert_disjoint_seed_domains(dev, ev)
        self.assertTrue(max(dev) < EVAL_SEED_START)
        self.assertTrue(min(ev) >= EVAL_SEED_START)
        self.assertTrue(max(ev) < RED_TRAIN_SEED_FLOOR)
        self.assertTrue(DEV_SEED_START < EVAL_SEED_START)

    def test_overlap_is_rejected(self):
        with self.assertRaises(ValueError):
            assert_disjoint_seed_domains([70_000], [70_000])
        with self.assertRaises(ValueError):
            assert_disjoint_seed_domains([30_000], [10_000_000])


class MatchedFairness(unittest.TestCase):
    def test_matched_initial_evidence_and_workloads_across_blue(self):
        for case, target in (
            (CASE_QUIET, None),
            (CASE_PROVOCATION, 'alice'),
            (CASE_GENUINE, 'bob'),
            (CASE_PROVOCATION, 'shared_service'),
        ):
            with self.subTest(case=case, target=target):
                matched = run_matched_blue_episode(
                    case=case, seed=70_001, quality='medium', target=target,
                )
                schedules = [matched[name]['red_schedule'] for name in BLUE_POLICIES]
                workloads = [matched[name]['workload'] for name in BLUE_POLICIES]
                self.assertEqual(schedules[0], schedules[1])
                self.assertEqual(schedules[1], schedules[2])
                self.assertEqual(workloads[0], workloads[1])
                self.assertEqual(workloads[1], workloads[2])
                self.assertTrue(matched_new_alert_evidence(
                    {name: matched[name]['trace'] for name in BLUE_POLICIES}
                ))

    def test_repeatable_evaluation_cases(self):
        first = run_matched_blue_episode(
            case=CASE_PROVOCATION, seed=70_010, quality='low', target='alice',
        )
        second = run_matched_blue_episode(
            case=CASE_PROVOCATION, seed=70_010, quality='low', target='alice',
        )
        for name in BLUE_POLICIES:
            self.assertEqual(first[name]['summary'], second[name]['summary'])
            self.assertEqual(first[name]['trace'], second[name]['trace'])

    def test_targeted_red_schedules_use_requested_resource(self):
        red = TargetedScriptedRed('provocation', target='bob')
        actions = [red.act(None, t) for t in range(6)]
        self.assertEqual(actions[0], ('provoke', 'bob'))
        self.assertEqual(actions[2], ('wait', 'none'))
        attack = TargetedScriptedRed('genuine', target='alice')
        self.assertEqual(attack.act(None, 0), ('attack', 'alice'))
        self.assertEqual(attack.act(None, 9), ('wait', 'none'))


class FrozenCalibration(unittest.TestCase):
    def test_frozen_thresholds_load_and_reject_eval_contamination(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'blue_policy_v2'
            ensure_safe_out_dir(out)
            policies = calibrate_policies(
                development_episodes=4, target_containment=0.85,
            )
            good = {
                'protocol': 'blue_policy_v2',
                'frozen': True,
                'calibration_quality': CALIBRATION_QUALITY,
                'development_seeds': list(development_seeds(4)),
                'evaluation_seed_start': EVAL_SEED_START,
                'policies': policies,
            }
            path = out / 'calibration.json'
            write_json(path, good)
            loaded = load_frozen_calibration(path)
            self.assertTrue(loaded['frozen'])
            for name in BLUE_POLICIES:
                self.assertIn('parameters', loaded['policies'][name])

            contaminated = dict(good)
            contaminated['development_seeds'] = [EVAL_SEED_START]
            bad_path = out / 'bad.json'
            write_json(bad_path, contaminated)
            with self.assertRaises(ValueError):
                load_frozen_calibration(bad_path)

            unfrozen = dict(good)
            unfrozen['frozen'] = False
            unfrozen_path = out / 'unfrozen.json'
            write_json(unfrozen_path, unfrozen)
            with self.assertRaises(ValueError):
                load_frozen_calibration(unfrozen_path)

    def test_protected_legacy_outputs_are_refused(self):
        with self.assertRaises(ValueError):
            ensure_safe_out_dir(Path('outputs'))
        with self.assertRaises(ValueError):
            ensure_safe_out_dir(Path('outputs/results_summary.md'))

    def test_thresholds_remain_fixed_when_quality_changes(self):
        # Tiny calibration then confirm the same kwargs object is used at two
        # qualities (cross-quality freeze is a protocol rule, not re-tuning).
        policies = calibrate_policies(development_episodes=3, target_containment=0.85)
        calibration = {
            name: {'parameters': policies[name]['parameters']} for name in BLUE_POLICIES
        }
        low = run_matched_blue_episode(
            case=CASE_GENUINE, seed=70_020, quality='low',
            target='shared_service', calibration={
                name: {'parameters': calibration[name]['parameters']}
                for name in BLUE_POLICIES
            },
        )
        high = run_matched_blue_episode(
            case=CASE_GENUINE, seed=70_020, quality='high',
            target='shared_service', calibration={
                name: {'parameters': calibration[name]['parameters']}
                for name in BLUE_POLICIES
            },
        )
        for name in BLUE_POLICIES:
            self.assertEqual(low[name]['blue_kwargs'], high[name]['blue_kwargs'])
            self.assertEqual(low[name]['blue_kwargs'], policies[name]['parameters'])


class QuietAndScriptedIntegrity(unittest.TestCase):
    def test_quiet_case_has_no_new_alerts(self):
        summary, trace = run_episode(
            'immediate', TargetedScriptedRed('no_red'), seed=70_030,
            quality='medium',
        )
        self.assertTrue(all(turn['alert_kind'] == 'no_new_alert' for turn in trace))
        self.assertEqual(summary['attack_attempts'], 0)
        self.assertGreater(summary['attempted_work'], 0)


if __name__ == '__main__':
    unittest.main()
