"""Exercise selection and evidence checks independent of audio extraction."""
import unittest
from unittest.mock import patch

from coaching import coach


def report(**changes):
    return dict(dict(start=1., end=7., trusted=True, ambiguous=False, findings=[]), **changes)


class LessonTests(unittest.TestCase):
    def setUp(self):
        self.pitch = dict(kind="pitch", start=3., end=3.4, cents=-110)
        self.first = coach(report(findings=[self.pitch]), [], False)

    def test_longer_take_improves_target_then_advances(self):
        closer = coach(report(end=12., probe=dict(coverage=.9, median_cents=75)), [self.first], False)
        self.assertEqual(closer["goal"]["error"], 75)
        self.assertEqual(closer["detail"], self.first["detail"])
        self.assertEqual(closer["drill_id"], self.first["drill_id"])
        self.assertEqual(closer["progress_id"], "closer")
        self.assertIn("closer", closer["progress"])
        clear = coach(report(end=14., probe=dict(coverage=.95, median_cents=20)), [closer], False)
        self.assertEqual(clear["kind"], "clear")
        self.assertEqual(clear["cue_id"], "connect")
        self.assertEqual(clear["progress_id"], "reached")
        self.assertIsNone(clear["goal"])
        self.assertEqual(clear["start"], 3.)

    def test_unverified_takes_preserve_goal(self):
        last = self.first
        for take in (report(ambiguous=True), report(trusted=False), report(start=5.),
                     report(probe=dict(coverage=.2, median_cents=0))):
            last = coach(take, [last], False)
            self.assertEqual(last["goal"], self.first["goal"])
            self.assertNotIn("progress", last)

    def test_stall_changes_drill_without_calling_model(self):
        with patch("coaching.choose") as choose:
            retry = coach(report(probe=dict(coverage=1., median_cents=120, signed_cents=120)), [self.first], True)
            choose.assert_not_called()
        self.assertNotEqual(retry["detail"], self.first["detail"])
        self.assertIn("lower", retry["title"])
        self.assertEqual(retry["cue_id"], "lower")
        self.assertNotEqual(retry["drill_id"], self.first["drill_id"])

    def test_model_timeout_preserves_priority(self):
        rhythm = dict(kind="rhythm", start=2., end=4., spacing="wider")
        with patch("coaching.choose", side_effect=TimeoutError) as choose:
            cue = coach(report(findings=[rhythm, self.pitch]), [], True)
            choose.assert_called_once()
        self.assertEqual(cue, self.first)

    def test_transition_needs_movement_evidence(self):
        movement = dict(kind="transition", start=2., end=2.4, direction="up")
        cue = coach(report(findings=[movement]), [], False)
        for ok, kind in [(None, "retry"), (False, "transition"), (True, "clear")]:
            result = coach(report(probe=dict(coverage=1., movement_ok=ok)), [cue], False)
            self.assertEqual(result["kind"], kind)
