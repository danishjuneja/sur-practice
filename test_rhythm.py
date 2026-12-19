"""Tests for rhythm tool eligibility and timing evidence."""

import unittest
from unittest.mock import patch

import numpy as np

from analysis_engine import DT, align
from rhythm import eligible_intervals, relative_rhythm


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
