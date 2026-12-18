# Sur practice

> **Work in Progress** — Sur is an early pilot. Feedback and practice flows are still evolving.

Sur is a local singing tutor for practicing a song one phrase at a time. Upload a reference, sing a take in a comfortable key, and get one passage to work on. When you return to the song, Sur restores your latest cue, key settings, and practice range.

The pilot is designed around Hindi film songs. Each new song starts from its audio reference. You can try an unfamiliar song without preparing lyrics, a score, or song-specific teaching rules.

## Quick start

Use Python 3.13. From the repository root on Windows:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Open the [practice studio](http://127.0.0.1:8765). On a machine with the virtual environment already set up, only the last command is needed. FFmpeg is provided by `imageio-ffmpeg`. A solo reference and the built-in coaching rules are enough for a first session.

1. **Add a reference.** Give the song a name and upload a clean vocal recording. The studio prepares the pitch contour once and shows it above the audio player.
2. **Sing a take.** Listen on headphones, then record with the microphone or upload a solo take. A single phrase is enough. If you transpose, choose the key offset or enter both Sa frequencies. Playback stays in the reference key.
3. **Analyze and retry.** Sur locates the passage and offers a cue. Use **Practice the line** to hear it in context. If the same melody occurs twice, select the intended section to help Sur identify which rendition you sang.
4. **Return to the song.** Replay earlier takes and continue from the saved passage. After a clear take, **Continue in context** includes more of the surrounding line. The practice window follows pauses in the reference.

## Architecture

![Sur practice data flow from reference upload through audio analysis, local coaching, saved history and retry](docs/architecture.svg)

[Open the diagram at full size](docs/architecture.svg) · [Editable Excalidraw scene](docs/architecture.excalidraw) — download the scene and open it in Excalidraw to edit the labels and connections.

| Stage | What happens |
| --- | --- |
| Prepare audio | FFmpeg decodes the recording. For a mixed reference, a local UVR model estimates the accompaniment and the engine subtracts it. librosa pYIN estimates vocal pitch every 20 ms. |
| Find the passage | The engine applies the requested transposition and uses subsequence dynamic time warping to match the take within the selected reference range. |
| Measure differences | Python checks steady pitch landings, pitch movements that fall short of the reference, and spacing between vocal entries relative to the singer’s own pace. A uniformly slower rendition can still match. |
| Choose a cue | A clear comparison advances the practice window. An uncertain match asks for a narrower section. When there are findings, the optional diagnostic model call selects one, then the teacher call chooses between two predefined drills for it. |
| Remember the session | Each saved attempt includes the measured report, selected cue, key, and practice range. The model sees up to three recent cues from this song. Progress compares median pitch difference against a recent take covering a similar passage in the same key. |

Pitch tracking, alignment, thresholds, and practice windows use fixed algorithms. Both coaching roles use the same local language model with different prompts. Its choices are bounded to the measured findings and available drills. The app labels rules-based feedback when model coaching is disabled or unavailable.

## Optional setup

**Full-song references.** Select **Full song with instruments** when uploading a mixed recording. Install the `UVR-MDX-NET-Inst_HQ_3.onnx` checkpoint and point `SUR_MDX_MODEL` at the file. Windows installations of Ultimate Vocal Remover are also checked at the app’s default model path. Listen to the prepared vocal before relying on it; backing singers and instrumental bleed can distort the pitch contour.

**Local coaching agents.** With Ollama running locally, install the default model with `ollama pull qwen2:7b` and leave **Use local coaching agents** enabled. Ollama receives numerical findings and cue history. Audio stays on disk.

| Setting | Default | Purpose |
| --- | --- | --- |
| `SUR_DATA` | `data/` next to `app.py` | Root for the practice library |
| `SUR_PORT` | `8765` | Loopback HTTP port |
| `SUR_MODEL` | `qwen2:7b` | Installed Ollama chat model at `127.0.0.1:11434` |
| `SUR_MDX_MODEL` | Windows UVR installation path | Path to the supported separation checkpoint |

## Storage and pilot limits

Sur runs as a single-user Flask application served by Waitress on loopback. The app accepts audio from one second to six minutes, with a 64 MiB request limit. One analysis runs at a time; a simultaneous upload receives HTTP 429 and can be retried after the current one finishes.

The local `data/` directory is excluded from Git. `practice.sqlite` holds song metadata and attempt records. Each reference or take has an asset folder containing `voice.wav` for replay and `pitch.npy` for analysis. The original upload is removed after preparation. To back up a practice library, stop the app and copy the whole data directory.

Feedback is tied to timestamps. Lyric recognition, named ornament grading, and absolute beat tracking are outside the current pilot. “Clear” means the implemented checks found no reliable correction. Whether a meend or murki suits the song still needs a singer’s judgment.

## Code and verification

| File | Responsibility |
| --- | --- |
| [app.py](app.py) | HTTP endpoints, upload lifecycle, persistence, and practice progress |
| [analysis_engine.py](analysis_engine.py) | Decoding, vocal separation, pitch tracking, alignment, and phrase boundaries |
| [coaching.py](coaching.py) | Diagnostic and teacher selection, with rules-based fallbacks |
| [static/studio.js](static/studio.js) | Microphone capture, playback, retries, and song history |
| [test_pilot.py](test_pilot.py) | Generated-audio and pitch-contour regression tests |

```powershell
.\.venv\Scripts\python.exe -m unittest -v test_pilot
```

The suite covers transposition, repeated passages, tempo changes, local rhythm deviations, phrase context, and saved feedback. These tests verify the pipeline’s behavior. Teaching effectiveness needs evaluation on learner recordings.
