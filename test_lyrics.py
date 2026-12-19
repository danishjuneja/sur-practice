import unittest

from evaluate_lyrics import score


class LyricsEvaluationTests(unittest.TestCase):
    def setUp(self):
        self.labels = {
            "a": dict(song="first", split="dev", section="intro", word_error="0"),
            "b": dict(song="second", split="test", section="repeat2", word_error="0"),
            "c": dict(song="second", split="test", section="intro", word_error="1"),
        }
        self.predictions = {
            "b": dict(ranking="repeat1 repeat2", correction="1"),
            "c": dict(ranking="", correction=""),
        }

    def test_abstention_is_counted_separately_from_a_false_correction(self):
        self.assertEqual(score(self.labels, self.predictions), dict(
            clips=2, correct_top1=0, correct_top3=1, section_abstentions=1,
            clean_clips=1, false_word_flags=1, error_clips=1, detected_errors=0, word_abstentions=1))

    def test_no_silent_drops_or_shared_songs(self):
        with self.assertRaises(ValueError):
            score(self.labels, {"b": self.predictions["b"]})
        self.labels["a"]["song"] = "second"
        with self.assertRaises(ValueError):
            score(self.labels, self.predictions)
