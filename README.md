# Sur practice

A single-learner singing studio that runs on localhost. Add a song, record or upload a take, listen to one coaching cue, and repeat. Each song keeps its own recording history in SQLite. Raw takes and prepared audio stay on the machine.

## Run on this PC

From PowerShell in this folder:

    .\.venv\Scripts\python.exe app.py

Open http://127.0.0.1:8765. The prepared pilot library on this PC includes the supplied recording of *Kahin Door Jab Din Dhal Jaaye*. Use headphones for the reference and record a solo voice. For a short retry, select the phrase in seconds or use **Practice this passage** on an existing cue. Same-key comparison is the default. Change the key offset or enter both Sa frequencies if the learner transposes. The key setting changes the comparison; playback uses the uploaded pitch.

## Setup on another machine

Use Python 3.13, create a virtual environment and install `requirements.txt`. FFmpeg comes from imageio-ffmpeg. Solo references work with no model download. For mixed songs, set `SUR_MDX_MODEL` to the UVR `UVR-MDX-NET-Inst_HQ_3.onnx` checkpoint. On Windows the app also checks Ultimate Vocal Remover's standard local installation path. The checkpoint predicts accompaniment, which the engine subtracts to estimate the vocal. Listen back before relying on a mixed reference.

Local coaching uses Ollama at 127.0.0.1:11434 with `qwen2:7b` by default. Set `SUR_MODEL` to use another installed chat model. The diagnostic agent selects among measured findings and the teacher selects a relevant drill using recent attempts. If Ollama is unavailable or returns an invalid choice, the app uses a rules-based cue and labels it. Clear or uncertain comparisons use rules directly. Recordings are never sent to Ollama.

## Pilot behavior

- Reference analysis runs once per upload. The engine keeps continuous pYIN pitch tracks, aligns a matching passage, and checks steady pitch landings, direction of movement, and local entry spacing relative to the singer's own tempo. A possible repeated match asks for a narrower reference window.
- Local feedback is in reference timestamps. The learner can replay a take, practice a suggested window, and revisit prior cues. Progress compares matched passages in the same key. These measurements are experimental and require comparison with a singer's judgment.
- Practice windows follow pauses in the reference. After a clear take the next window includes the surrounding phrase. Rhythm cues require multiple matching vocal entries. The pilot has no lyric transcription, automatic ornament grading or absolute beat-onset grading. The engine assumes a solo learner recording. Mixed references may contain residual accompaniment or backing voices.
- Data defaults to `data/` beside the app. Set `SUR_DATA` to use a separate library. Set `SUR_PORT` to change the port. Keep this single-user service on loopback. Audio processing is bounded to one request at a time, six minutes and 64 MB per upload. Processing time depends on the CPU and clip length.

## Verification

    .\.venv\Scripts\python.exe -m unittest -v test_pilot

The tests generate local fixtures for transposition, repeated passages, slower retries, mistake detection, and saved feedback. Real learner accuracy and teaching effectiveness need separate listening tests.
