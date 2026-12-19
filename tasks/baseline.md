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

## After migration

- All 20 Python tests passed. The Next production build and TypeScript checks passed.
- Using a temporary library, the latest Kahin Door recording offered 3.60?7.98 and 33.08?35.62 seconds. Choosing the first kept the original take ID. Repeating the identical recording retained the pitch goal and changed the drill. Keep this identical-audio check in every progress evaluation.
- Local API submission to the ambiguity response took 4.63 seconds cold and 0.61 seconds warm in one run, with the model disabled. These are sample observations, not latency guarantees.
- Chrome checks used a temporary copy of the library and simulated microphone input. Covered refresh, upload, audio seeking, history, automatic analysis on stop and resolving a synthetic repeat without duplicating a take.
- Still needed from the pilot session are a second human-sung Hindi film reference, a physical microphone trial, and a singer's judgment on cue usefulness.

## Run the local pilot

From the repository root with the Python virtual environment prepared, run the following in separate PowerShell terminals. Use a free backend port and set the same address in the web terminal if another local instance is already running.

~~~powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:SUR_PORT = "8766"
.\.venv\Scripts\python.exe app.py
~~~

~~~powershell
$env:SUR_API_ORIGIN = "http://127.0.0.1:8766"
npm --prefix web ci
npm --prefix web run build
npm --prefix web start
~~~

Open [the local studio](http://127.0.0.1:3000). Use one studio at a time when sharing the same practice library.
