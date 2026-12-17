"""Regression checks for transposed takes, partial retries, and song history."""
import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from scipy.io import wavfile
from analysis_engine import align, practice_context, DT
from coaching import coach


def recording(notes):
    rate = 16000
    parts = []
    for note in notes:
        t = np.arange(int(rate * .53)) / rate
        env = np.minimum(1, np.minimum(t, t[-1] - t) * 80)
        phase = 2 * np.pi * 440 * 2**((note-69)/12) * t
        parts.append(env * (.35*np.sin(phase) + .08*np.sin(2*phase)))
        parts.append(np.zeros(1200))
    out = io.BytesIO()
    wavfile.write(out, rate, (np.concatenate(parts)*32767).astype("int16"))
    out.seek(0)
    return out


class PilotTests(unittest.TestCase):
    def test_partial_and_transposed(self):
        reference = np.repeat([60.,64,62,67,65,70,64,60], 35)
        take = reference[70:210] + 3
        result = align(reference, take, 3, 0, len(reference)*DT)
        self.assertTrue(result["trusted"])
        self.assertFalse(result["ambiguous"])
        self.assertLess(abs(result["start"] - 70*DT), .08)
        self.assertEqual(result["median_cents"], 0)

    def test_repetition_requires_disambiguation(self):
        phrase = np.repeat([60.,64,67,65], 32)
        ref = np.concatenate([phrase, np.full(40,np.nan), phrase])
        result = align(ref, phrase, 0, 0, len(ref)*DT)
        self.assertTrue(result["ambiguous"])
        self.assertEqual(coach(result, [], False)["kind"], "uncertain")

    def test_slow_retry_inside_window(self):
        ref = np.repeat([60.,62,64,67], 40)
        take = np.repeat([60.,62,64,67], 54)
        result = align(ref, take, 0, 0, len(ref)*DT)
        self.assertTrue(result["trusted"])
        self.assertEqual(result["findings"], [])

    def test_faster_reprise_keeps_pitch_movements(self):
        notes = [60.,64,61,67,65,71,63,66]
        ref = np.repeat(notes, 40)
        result = align(ref, np.repeat(notes, 32), 0, 0, len(ref)*DT)
        self.assertTrue(result["trusted"])
        self.assertEqual(result["findings"], [])

    def test_local_spacing_after_tempo_normalization(self):
        def phrase(lengths):
            return np.concatenate([np.r_[np.full(n, pitch), np.full(10, np.nan)]
                                   for n, pitch in zip(lengths, [60.,65,62,68,64])])
        ref = phrase([35]*5)
        for lengths, expect in [([55]*5, False), ([55,125,55,55,55], True)]:
            report = align(ref, phrase(lengths), 0, 0, len(ref)*DT)
            self.assertTrue(report["trusted"])
            self.assertEqual(any(f["kind"] == "rhythm" for f in report["findings"]), expect)

    def test_context_follows_phrases(self):
        ref = np.r_[np.full(75,60.),np.full(20,np.nan),np.full(180,64.),np.full(20,np.nan),np.full(90,65.)]
        self.assertEqual(practice_context(ref,2.5,3,len(ref)*DT),[1.7,5.7])
        self.assertEqual(practice_context(ref,2.5,3,len(ref)*DT,True),[1.7,7.7])

    def test_full_session(self):
        from app import app, db
        with tempfile.TemporaryDirectory() as directory, patch("app.DATA", Path(directory)):
            with db() as conn:
                conn.executescript("CREATE TABLE songs(id TEXT PRIMARY KEY,title TEXT,duration REAL,source TEXT); CREATE TABLE attempts(id TEXT PRIMARY KEY,song TEXT,result TEXT);")
            client = app.test_client()
            notes = [62,64,69,67,65,72,64,62]
            r = client.post("/api/songs", data={"audio":(recording(notes),"ref.wav"),"title":"Fixture"})
            self.assertEqual(r.status_code,201,r.data)
            song = r.json["id"]
            for attempt in ([62,64,71,67,65,72,64,62], notes):
                r = client.post("/api/songs/"+song+"/attempts", data={"audio":(recording(attempt),"take.wav")})
                self.assertEqual(r.status_code,201,r.data)
                self.assertTrue(r.json["report"]["trusted"])
                if attempt != notes:
                    self.assertEqual(r.json["cue"]["kind"],"pitch")
                else:
                    self.assertEqual(r.json["cue"]["kind"],"clear")
            self.assertIsNotNone(r.json["progress"])
            saved = client.get("/api/songs/"+song).json
            self.assertEqual(len(saved["attempts"]),2)
            self.assertEqual(saved["attempts"][0]["cue"]["kind"],"clear")
            with client.get("/audio/"+song) as r:
                self.assertEqual(r.status_code,200)


if __name__ == "__main__":
    unittest.main()
