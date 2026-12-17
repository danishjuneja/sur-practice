import contextlib
import json
import math
import os
import shutil
import sqlite3
import threading
from pathlib import Path
from uuid import uuid4
from urllib.parse import urlsplit

import numpy as np
from flask import Flask, abort, jsonify, render_template, request, send_file
from waitress import serve

from analysis_engine import align, prepare, practice_context
from coaching import coach

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 64 * 1024 * 1024
DATA = Path(os.environ.get("SUR_DATA", Path(__file__).parent / "data")).resolve()
DATA.mkdir(parents=True, exist_ok=True)
audio_slot = threading.BoundedSemaphore(1)


@contextlib.contextmanager
def db():
    with contextlib.closing(sqlite3.connect(DATA / "practice.sqlite", timeout=10)) as conn:
        conn.row_factory = sqlite3.Row
        with conn:
            yield conn


with db() as conn:
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS songs(id TEXT PRIMARY KEY, title TEXT, duration REAL, source TEXT);
    CREATE TABLE IF NOT EXISTS attempts(id TEXT PRIMARY KEY, song TEXT, result TEXT);
    CREATE INDEX IF NOT EXISTS attempts_song ON attempts(song);
    """)


@app.before_request
def local_only():
    host = urlsplit(request.host_url).hostname
    if host not in {"localhost", "127.0.0.1", "::1"}:
        abort(403)
    if request.method == "POST" and request.headers.get("Origin") not in (None, request.host_url.rstrip("/")):
        abort(403)


@app.errorhandler(ValueError)
def invalid(err):
    return jsonify(error=str(err)), 400


@app.errorhandler(413)
def large(_):
    return jsonify(error="Choose a file smaller than 64 MB."), 413


@app.errorhandler(429)
def occupied(_):
    return jsonify(error="Another recording is being analyzed. Retry shortly."), 429


@contextlib.contextmanager
def new_audio():
    file = request.files.get("audio")
    if not file:
        raise ValueError("Choose or record an audio file first.")
    if not audio_slot.acquire(blocking=False):
        abort(429, "Another recording is being analyzed. Retry shortly.")
    folder = DATA / uuid4().hex
    try:
        folder.mkdir()
        file.save(folder / "upload")
        yield folder
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    finally:
        audio_slot.release()


def get_song(song_id):
    with db() as conn:
        row = conn.execute("SELECT * FROM songs WHERE id=?", (song_id,)).fetchone()
    if row is None:
        abort(404)
    return dict(row)


def attempts(song_id, limit=50):
    with db() as conn:
        return [json.loads(r[0]) for r in conn.execute(
            "SELECT result FROM attempts WHERE song=? ORDER BY rowid DESC LIMIT ?", (song_id, limit))]


@app.get("/")
def home():
    return render_template("index.html")


@app.get("/api/songs")
def songs():
    with db() as conn:
        return jsonify([dict(row) for row in conn.execute("SELECT * FROM songs ORDER BY rowid DESC")])


@app.post("/api/songs")
def add_song():
    title = request.form.get("title", "").strip()[:160] or "Untitled recording"
    source = request.form.get("source", "solo")
    if source not in {"solo", "mix"}:
        raise ValueError("Choose solo voice or full mix.")
    with new_audio() as folder:
        duration = prepare(folder / "upload", folder, source == "mix")
        (folder / "upload").unlink()
        with db() as conn:
            conn.execute("INSERT INTO songs VALUES (?,?,?,?)", (folder.name, title, duration, source))
    return jsonify(get_song(folder.name)), 201


@app.get("/api/songs/<song_id>")
def song_detail(song_id):
    song = get_song(song_id)
    contour = np.load(DATA / song_id / "pitch.npy")
    step = max(1, len(contour) // 900)
    return jsonify(song=song, attempts=attempts(song_id),
                   contour=[round(float(x), 1) if np.isfinite(x) else None for x in contour[::step]])


@app.get("/audio/<asset>")
def audio(asset):
    if len(asset) != 32 or any(c not in "0123456789abcdef" for c in asset):
        abort(404)
    path = DATA / asset / "voice.wav"
    if not path.is_file():
        abort(404)
    return send_file(path, mimetype="audio/wav", conditional=True)


@app.post("/api/songs/<song_id>/attempts")
def add_attempt(song_id):
    song = get_song(song_id)
    start = float(request.form.get("start") or 0)
    end = float(request.form.get("end") or song["duration"])
    shift = float(request.form.get("shift") or 0)
    reference_sa, learner_sa = request.form.get("referenceSa"), request.form.get("learnerSa")
    if reference_sa or learner_sa:
        if not reference_sa or not learner_sa or not all(50 <= float(f) <= 1000 for f in (reference_sa, learner_sa)):
            raise ValueError("Enter both Sa frequencies between 50 and 1000 Hz.")
        shift = 12 * math.log2(float(learner_sa) / float(reference_sa))
    if not (math.isfinite(start) and math.isfinite(end) and 0 <= start < end <= song["duration"]+.01
            and end - start >= .6 and -24 <= shift <= 24):
        raise ValueError("Choose a passage of at least 0.6 seconds inside the reference and a valid key offset.")
    with new_audio() as folder:
        prepare(folder / "upload", folder)
        (folder / "upload").unlink()
        reference = np.load(DATA / song_id / "pitch.npy")
        report = align(reference, np.load(folder / "pitch.npy"), shift, start, end)
        previous = attempts(song_id, 4)
        history = [x["cue"] for x in previous]
        cue = coach(report, history, request.form.get("agents") == "on")
        cue["context"] = practice_context(reference, cue["start"], cue["end"], song["duration"], cue["kind"] == "clear")
        progress = None
        for prior in previous:
            old = prior["report"]
            if (report["trusted"] and old["trusted"] and not report["ambiguous"] and not old["ambiguous"]
                    and abs(prior["shift"] - shift) < .1 and abs(report["start"] - old["start"]) < .4
                    and abs(report["end"] - old["end"]) < .4):
                progress = f"Median pitch difference on comparable takes: {old['median_cents']} → {report['median_cents']} cents."
                break
        result = dict(id=folder.name, cue=cue, report=report, shift=shift, practice=[start, end],
                      referenceSa=reference_sa, learnerSa=learner_sa, progress=progress)
        with db() as conn:
            conn.execute("INSERT INTO attempts VALUES (?,?,?)", (folder.name, song_id, json.dumps(result)))
    return jsonify(result), 201


if __name__ == "__main__":
    serve(app, host="127.0.0.1", port=int(os.getenv("SUR_PORT", 8765)), threads=4,
          max_request_body_size=app.config["MAX_CONTENT_LENGTH"])
