# Pilot baseline before migration

Measured against 42b4c0a with the local Python environment. All seven original unittest cases passed. These observations describe the algorithm, not a teacher's assessment.

| Input | Observed | Desired behavior |
| --- | --- | --- |
| Kahin Door reference contour from 2 to 7 seconds | Matched 2.00–6.98, no finding | Accept |
| Same reference from 2 to 10 seconds at half speed (duplicate frames) | Matched 1.44–10.14, no finding | Allow slower singing |
| Latest saved 5.94 second take | Saved match 3.60–7.98 with low pitch and missed rise. Whole-song search instead found an ambiguous 33.08–35.62 | Offer alternatives when uncertain |
| Synthetic Twinkle opening | Matched 0–5.18, no finding | Accept |
| Fifth pitch raised two semitones | Found high pitch at 3.00–3.40 despite zero overall median error | Coach that landing |
| Full synthetic melody slowed from 32 to 46 frames per note | No finding | Accept |
| Duplicated phrase in test_pilot | Ambiguous | Let the learner choose |

Twinkle uses MIDI pitches 60 60 67 67 69 69 67 65 65 64 64 62 62 60 with six unvoiced frames after each note. The opening uses seven notes. No song-specific alignment hints were supplied for the synthetic examples. A second human-sung film song and singer review remain outstanding. Keep recordings outside Git.
