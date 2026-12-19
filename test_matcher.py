"""Regression cases for full-reference search and passage selection."""
import unittest

import numpy as np

from analysis_engine import DT, align


def contour(notes, frames=32):
    return np.repeat(np.array(notes, dtype=float), frames)


class MatcherTests(unittest.TestCase):
    def test_repeats_offer_playable_choices_and_resolve(self):
        phrase = contour([60, 64, 67, 65])
        second = len(phrase) + 40
        reference = np.r_[phrase, np.full(40, np.nan), phrase]
        report = align(reference, phrase, 0, second * DT, len(reference) * DT)

        self.assertEqual(report["status"], "ambiguous")
        self.assertEqual(report["findings"], [])
        candidates = report["candidates"]
        self.assertEqual(len(candidates), 2)
        self.assertAlmostEqual(candidates[0]["start"], second * DT, delta=.06)
        self.assertAlmostEqual(candidates[1]["start"], 0, delta=.06)
        for choice in candidates:
            self.assertGreater(choice["end"], choice["start"])
            resolved = align(reference, phrase, 0, second * DT, len(reference) * DT, choice=choice)
            self.assertEqual(resolved["status"], "matched")
            self.assertEqual((resolved["start"], resolved["end"]), (choice["start"], choice["end"]))

    def test_pause_distinguishes_same_melody_in_another_region(self):
        first = contour([60, 64, 67, 65])
        second = np.r_[first[:64], np.full(25, np.nan), first[64:]]
        offset = len(first) + 40
        reference = np.r_[first, np.full(40, np.nan), second]
        report = align(reference, second, 0, 0, len(first) * DT)

        self.assertEqual(report["status"], "matched")
        self.assertAlmostEqual(report["start"], offset * DT, delta=.06)

    def test_longer_slower_take_extends_beyond_practice_region(self):
        notes = [60, 64, 67, 65, 70, 62]
        reference = contour([57, 58, *notes, 57, 55])
        report = align(reference, contour(notes, 48), 0, 64 * DT, 128 * DT)

        self.assertEqual(report["status"], "matched")
        self.assertAlmostEqual(report["start"], 64 * DT, delta=.06)
        self.assertAlmostEqual(report["end"], 256 * DT, delta=.06)

    def test_off_pitch_and_unfamiliar_are_distinct_from_unusable(self):
        notes = [60, 64, 67, 65, 70, 62]
        reference = contour(notes)
        end = len(reference) * DT
        off_pitch = align(reference, contour([60, 64, 68, 65, 70, 62]), 0, 0, end)
        unfamiliar = align(reference, contour([85, 86, 88, 89, 84, 86]), 0, 0, end)
        unusable = align(reference, np.full(90, np.nan), 0, 0, end)

        self.assertEqual(off_pitch["status"], "matched")
        self.assertTrue(any(finding["kind"] == "pitch" for finding in off_pitch["findings"]))
        self.assertEqual(unfamiliar["status"], "unmatched")
        self.assertEqual(unusable["status"], "unusable")

    def test_same_performance_cannot_resolve_its_own_finding(self):
        reference = contour([60, 64, 67, 65, 70, 62])
        take = contour([60, 64, 67, 65, 70, 62], 38)
        take[79:91] -= .8
        end = len(reference) * DT
        goal = align(reference, take, 0, 0, end)["findings"][0]
        retry = align(reference, take, 0, 0, end, probe=goal)
        self.assertEqual(retry["probe"]["median_cents"], abs(goal["cents"]))

    def test_probe_measures_pitch_and_transition_on_comparable_passage(self):
        reference = contour([60, 64, 67, 65, 70, 62])
        end = len(reference) * DT
        pitch_goal = dict(kind="pitch", start=64 * DT, end=96 * DT)
        transition_goal = dict(kind="transition", start=54 * DT, end=74 * DT)
        report = align(reference, reference, 0, 0, end, probe=pitch_goal)
        shorter = align(reference, reference[:48], 0, 0, end, probe=pitch_goal)
        movement = align(reference, reference, 0, 0, end, probe=transition_goal)

        self.assertEqual(report["probe"], {"median_cents": 0, "signed_cents": 0, "coverage": 1.0})
        self.assertIsNone(shorter["probe"])
        self.assertEqual(movement["probe"], {"movement_ok": True, "coverage": 1.0})


if __name__ == "__main__":
    unittest.main()
