"""Tests for rhythm tool eligibility and timing evidence."""

import unittest
from unittest.mock import patch

import numpy as np

from analysis_engine import DT, align
from rhythm import anchored_rhythm, eligible_intervals, relative_rhythm


def phrase(notes):
    return np.concatenate([np.r_[np.full(30, note), np.full(12, np.nan)] for note in notes])


class RhythmEligibilityTests(unittest.TestCase):
    def test_repeated_passage_skips_rhythm_until_resolved(self):
        take = phrase([60, 64, 67, 65, 70])
        reference = np.r_[take, np.full(48, np.nan), take]
        with patch("analysis_engine.relative_rhythm", wraps=relative_rhythm) as rhythm:
            report = align(reference, take, 0, 0, len(take) * DT)
            self.assertEqual(report["status"], "ambiguous")
            rhythm.assert_not_called()

            report = align(reference, take, 0, 0, len(take) * DT, choice=report["candidates"][0])
            self.assertEqual(report["status"], "matched")
            rhythm.assert_called_once()

    def test_sparse_landmarks_skip_rhythm(self):
        take = phrase([60, 64, 67])
        with patch("analysis_engine.relative_rhythm") as rhythm:
            report = align(take, take, 0, 0, len(take) * DT)
            self.assertEqual(report["status"], "matched")
            rhythm.assert_not_called()

    def test_sparse_coverage_skips_rhythm_even_with_accurate_entry_landmarks(self):
        reference = phrase([60, 64, 67, 65, 70])
        take = reference.copy()
        for start in range(0, len(take), 42):
            take[start + 10:start + 30] = np.nan
        self.assertIsNone(eligible_intervals(reference, take, np.arange(len(take))))

    def test_inaccurate_entry_landmarks_skip_rhythm_even_with_good_coverage(self):
        reference = phrase([60, 64, 67, 65, 70])
        take = reference.copy()
        for start in range(0, len(take), 42):
            take[start:start + 6] = np.nan
        self.assertIsNone(eligible_intervals(reference, take, np.arange(len(take))))


class RhythmTimingTests(unittest.TestCase):
    def test_uniformly_slower_free_tempo_reaches_tool_without_timing_cue(self):
        reference = phrase([60, 64, 67, 65, 70])
        take = np.repeat(reference, 2)
        with patch("analysis_engine.relative_rhythm", wraps=relative_rhythm) as rhythm:
            report = align(reference, take, 0, 0, len(reference) * DT)
            self.assertEqual(report["status"], "matched")
            rhythm.assert_called_once()
            self.assertFalse(any(item["kind"] == "rhythm" for item in report["findings"]))

    def test_local_pause_produces_relative_spacing_cue(self):
        reference = phrase([60, 64, 67, 65, 70])
        cut = 2 * 42
        delay = 36
        take = np.r_[reference[:cut], np.full(delay, np.nan), reference[cut:]]
        matched = np.r_[np.arange(cut), np.repeat(cut - 1, delay), np.arange(cut, len(reference))]
        intervals = eligible_intervals(reference, take, matched)
        self.assertEqual(list(relative_rhythm(intervals)), [(42, 120, "wider")])

    def test_anchored_entry_measures_displacement_without_treating_entry_as_skipped(self):
        findings = anchored_rhythm([0, 1, 2, 3], {0: 1, 1: 1.65, 2: 2, 3: 2.5},
                                   cue_time=1, beat_seconds=.5)
        self.assertEqual(findings, [{"kind": "displaced_entry", "beat": 1, "offset_seconds": .15}])

    def test_free_tempo_does_not_treat_a_missing_entry_as_rushing(self):
        reference = phrase([60, 64, 67, 65, 70, 62])
        matched = np.r_[np.arange(84), np.arange(126, len(reference))]
        intervals = eligible_intervals(reference, reference[matched], matched)
        self.assertEqual(len(intervals), 3)
        self.assertEqual(list(relative_rhythm(intervals)), [])

    def test_skipped_beat_is_interior_and_distinct_from_a_displaced_entry(self):
        findings = anchored_rhythm(range(5), {1: 1.5, 3: 2.5}, cue_time=1, beat_seconds=.5)
        self.assertEqual(findings, [{"kind": "skipped_beat", "beat": 2}])

    def test_anchored_feedback_requires_a_shared_clock(self):
        findings = anchored_rhythm([0, 1, 2], {0: 1, 2: 2}, cue_time=None, beat_seconds=.5)
        self.assertEqual(findings, [])
