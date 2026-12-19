# Sur practice

> **Work in Progress** — This local pilot focuses on Hindi film songs. Feedback is still being tested with singers.

Pick a song, sing a line in a comfortable key, and get one thing to work on. Sur finds the passage in the reference, lets you hear the marked part, and checks pitch or movement goals again on your next take. You can slow down or sing more of the line without matching the original clip length.

## Run the studio

Use Python 3.13, Node.js 24 and npm. Run these PowerShell commands from the repository root. A clean solo reference is enough to start. FFmpeg comes with `imageio-ffmpeg`.

**Terminal 1 · FastAPI**

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

**Terminal 2 · Next.js**

```powershell
npm --prefix web ci
npm --prefix web run build
npm --prefix web start
```

Open the [practice studio](http://127.0.0.1:3000). Keep both terminals running. On later visits, run the last command in each block. Rebuild after frontend changes. For development, use `npm --prefix web run dev` instead of the build and start commands.

The API defaults to port 8765 and still serves the original studio at its root. If that port is occupied, set `$env:SUR_PORT = "8766"` in terminal 1 and `$env:SUR_API_ORIGIN = "http://127.0.0.1:8766"` in terminal 2 before starting the servers. Use one studio at a time with the same library.

## Practice a song

1. **Add reference** — Upload a solo vocal. Keep pauses and repeated lines intact. Sur prepares the pitch contour once. You can use a new song without lyrics, a score, or custom rules.
2. **Listen** — Use headphones. If you sing in a different key, open **Passage and key settings** and enter a semitone offset or both Sa frequencies. The Sa pair takes precedence. Playback stays in the original key.
3. **Record take** — Stop recording to start analysis automatically. For an uploaded take, select **Analyze take**. If a line repeats, listen to the candidates and choose **Use passage**. Sur resolves the saved take in place.
4. **Record again** — Listen to the marked note or movement and try the exercise. If the goal persists, Sur can change the drill. Once the goal is met, sing it in a longer phrase.
5. **Return to the song** — The studio restores the latest cue, passage and key settings. Expand **History** for earlier recordings and measurements.

Choose English or Hindi under **Cue language**. **Play cue** and **Replay cue** use an on-device browser voice when available. Playback starts only when requested. Older cues without translation identifiers stay in English.

## Architecture

![Next.js sends recordings to FastAPI. The engine compares cached contours, checks the saved goal and returns a cue or a choice of passages.](docs/architecture.svg)

[Full-size diagram](docs/architecture.svg) · [Editable Excalidraw scene](docs/architecture.excalidraw)

| Component | Responsibility |
| --- | --- |
| [Next.js studio](web/app/page.tsx) | Captures and replays audio. A [same-origin proxy](web/app/proxy.ts) forwards uploads and byte-range requests for seeking. |
| [FastAPI and Uvicorn](app.py) | Validate local requests, run blocking audio work in a worker thread, and save each result. One audio analysis runs at a time. A competing analysis gets HTTP 429 and can be retried. |
| [Audio engine](analysis_engine.py) | FFmpeg decodes audio. librosa pYIN estimates pitch every 20 ms. Subsequence dynamic time warping compares the transposed contour and pauses across the full reference. The selected range helps order close matches. |
| [Rhythm checks](rhythm.py) | Compare spacing at the singer’s own pace only after the passage is resolved, with at least 60% voiced reference coverage and three reliable intervals between adjacent vocal entries. |
| [Lesson logic](coaching.py) | Prioritizes pitch, then movement, then spacing. Rechecks the active pitch or movement goal using local evidence. Missing coverage leaves it unverified. Changing the effective offset by 0.1 semitone or more starts a fresh comparison. |
| [Song memory](app.py) | SQLite stores each take’s report, cue, goal, key settings and practice range. The next comparison reads the latest saved state for that song. |

Pitch measurements, matching, progress checks and drill changes use fixed rules. With **Use local AI coach if available** enabled, a new finding can trigger one local Ollama call to choose between two exercises. Only the finding and exercise options go to the model. The rules still work if the model is busy, unavailable or times out.

## Optional setup and storage

- **Full mix** requires the UVR checkpoint `UVR-MDX-NET-Inst_HQ_3.onnx`. Set `SUR_MDX_MODEL` to its path or use the default Ultimate Vocal Remover installation on Windows. Listen to the estimated vocal before practicing. Backing voices and instruments can distort the contour.
- **Local AI** uses Ollama at `127.0.0.1:11434`. Install the default model with `ollama pull qwen2:7b` or set `SUR_MODEL` to another installed model. Model use is off by default.
- **Library** defaults to the Git-ignored `data/` directory. Set `SUR_DATA` on the Python server to move it. Stop the server and copy the whole directory for a backup. It contains `practice.sqlite` and each recording’s `voice.wav` and `pitch.npy`. Sur removes the original uploaded file after preparation.
- **Limits** are one second to six minutes per recording and 64 MiB per request, including form data. This is a single-user, loopback-only pilot.

## Verification and open questions

```powershell
.\.venv\Scripts\python.exe -m unittest discover -v
npm --prefix web run typecheck
.\.venv\Scripts\python.exe check_retrieval.py
```

The [retrieval check](check_retrieval.py) searches each saved reference for excerpts of its own contour at two speeds. It leaves history untouched. A hit can include the correct passage among several choices. Evaluating a different singer and deciding whether a cue helps require separate learner takes.

Live coaching measures relative spacing. The [offline timing prototype](rhythm.py) needs a shared cue and annotated entries to test early, late or skipped entries. [Hindi lyric matching](tasks/lyrics.md) awaits labeled comparisons. Sur does not grade named ornaments or decide whether a variation suits a raga.

[Ten-song pilot](tasks/songs.md) · [Baseline checks](tasks/baseline.md) · [Work queue](tasks/todo.md)
