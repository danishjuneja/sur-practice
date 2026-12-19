import contextlib
import json
import logging
import math
import os
import shutil
import sqlite3
import threading
from pathlib import Path
from time import perf_counter
from uuid import uuid4
from urllib.parse import urlsplit

import numpy as np
import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser
from starlette.exceptions import HTTPException as StarletteHTTPException

from analysis_engine import align, prepare, practice_context
from coaching import coach

ROOT = Path(__file__).parent
DATA = Path(os.environ.get("SUR_DATA", ROOT / "data")).resolve()
MAX_UPLOAD = 64 * 1024 * 1024
TOO_LARGE = "Choose a file smaller than 64 MB."
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
logger = logging.getLogger("uvicorn.error")
audio_slot = threading.BoundedSemaphore(1)
model_slot = threading.BoundedSemaphore(1)

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")


@contextlib.contextmanager
def db():
    with contextlib.closing(sqlite3.connect(DATA / "practice.sqlite", timeout=10)) as conn:
        conn.row_factory = sqlite3.Row
        with conn:
            yield conn


DATA.mkdir(parents=True, exist_ok=True)
with db() as conn:
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS songs(id TEXT PRIMARY KEY, title TEXT, duration REAL, source TEXT);
    CREATE TABLE IF NOT EXISTS attempts(id TEXT PRIMARY KEY, song TEXT, result TEXT);
    CREATE INDEX IF NOT EXISTS attempts_song ON attempts(song);
    """)


@app.middleware("http")
async def local_only(request, call_next):
    authority = request.headers.get("host", "")
    try:
        host = urlsplit(f"//{authority}").hostname
    except ValueError:
        host = None
    origin = request.headers.get("origin")
    if host not in LOCAL_HOSTS or (
        request.method == "POST" and origin not in (None, f"{request.url.scheme}://{authority}")
    ):
        return JSONResponse({"error": "Forbidden"}, status_code=403)
    return await call_next(request)


@app.exception_handler(ValueError)
async def invalid(_, err):
    return JSONResponse({"error": str(err)}, status_code=400)


@app.exception_handler(StarletteHTTPException)
async def http_error(_, err):
    return JSONResponse({"error": err.detail}, status_code=err.status_code, headers=err.headers)


class UploadTooLarge(MultiPartException):
    pass


async def limited_stream(request):
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > MAX_UPLOAD:
            raise UploadTooLarge(TOO_LARGE)
        yield chunk


@contextlib.asynccontextmanager
async def upload_form(request):
    length = request.headers.get("content-length")
    if length is not None and int(length) > MAX_UPLOAD:
        raise HTTPException(413, TOO_LARGE)
    content_type = request.headers.get("content-type", "").partition(";")[0].strip().lower()
    if content_type != "multipart/form-data":
        raise ValueError("Submit the recording or selected passage as form data.")
    parser = MultiPartParser(request.headers, limited_stream(request), max_files=1, max_fields=16)
    try:
        form = await parser.parse()
    except UploadTooLarge as err:
        raise HTTPException(413, TOO_LARGE) from err
    except MultiPartException as err:
        raise ValueError(err.message) from err
    try:
        if any(key != "audio" and isinstance(value, UploadFile) for key, value in form.multi_items()):
            raise ValueError("Submit the file in the audio field.")
        yield form
    finally:
        await form.close()


@contextlib.contextmanager
def analysis_slot():
    if not audio_slot.acquire(blocking=False):
        raise HTTPException(429, "Another recording is being analyzed. Retry shortly.")
    try:
        yield
    finally:
        audio_slot.release()


@contextlib.contextmanager
def timed(stage, asset_id):
    start = perf_counter()
    try:
        yield
    finally:
        logger.info("%s asset=%s elapsed=%.3fs", stage, asset_id, perf_counter() - start)


@contextlib.contextmanager
def asset_folder():
    folder = DATA / uuid4().hex
    folder.mkdir()
    try:
        yield folder
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise


def prepare_upload(file, folder, mix=False):
    if not isinstance(file, UploadFile) or not file.filename:
        raise ValueError("Choose or record an audio file first.")
    upload = folder / "upload"
    with upload.open("wb") as destination:
        shutil.copyfileobj(file.file, destination)
    with timed("audio_prepare", folder.name):
        duration = prepare(upload, folder, mix)
    upload.unlink()
    return duration


def get_song(song_id):
    with db() as conn:
        row = conn.execute("SELECT * FROM songs WHERE id=?", (song_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Song not found.")
    return dict(row)


def attempts(song_id, limit=50):
    with db() as conn:
        return [json.loads(r[0]) for r in conn.execute(
            "SELECT result FROM attempts WHERE song=? ORDER BY rowid DESC LIMIT ?", (song_id, limit))]


@app.api_route("/", methods=["GET", "HEAD"])
def home():
    return FileResponse(ROOT / "templates" / "index.html", media_type="text/html")


@app.get("/api/songs")
def songs():
    with db() as conn:
        return [dict(row) for row in conn.execute("SELECT * FROM songs ORDER BY rowid DESC")]


@app.post("/api/songs", status_code=201)
async def add_song(request: Request):
    async with upload_form(request) as form:
        return await run_in_threadpool(save_song, form)


def save_song(form):
    title = form.get("title", "").strip()[:160] or "Untitled recording"
    source = form.get("source", "solo")
    if source not in {"solo", "mix"}:
        raise ValueError("Choose solo voice or full mix.")
    with asset_folder() as folder:
        with analysis_slot():
            duration = prepare_upload(form.get("audio"), folder, source == "mix")
        with timed("persist_song", folder.name), db() as conn:
            conn.execute("INSERT INTO songs VALUES (?,?,?,?)", (folder.name, title, duration, source))
    return dict(id=folder.name, title=title, duration=duration, source=source)


@app.get("/api/songs/{song_id}")
def song_detail(song_id):
    song = get_song(song_id)
    contour = np.load(DATA / song_id / "pitch.npy")
    step = max(1, len(contour) // 900)
    return dict(song=song, attempts=attempts(song_id),
                contour=[round(float(x), 1) if np.isfinite(x) else None for x in contour[::step]])


def valid_asset(asset):
    return len(asset) == 32 and all(c in "0123456789abcdef" for c in asset)


@app.api_route("/audio/{asset}", methods=["GET", "HEAD"])
def audio(asset):
    if not valid_asset(asset):
        raise HTTPException(404, "Audio not found.")
    path = DATA / asset / "voice.wav"
    if not path.is_file():
        raise HTTPException(404, "Audio not found.")
    return FileResponse(path, media_type="audio/wav")


@app.post("/api/songs/{song_id}/attempts", status_code=201)
async def add_attempt(song_id: str, request: Request):
    async with upload_form(request) as form:
        return await run_in_threadpool(save_attempt, song_id, form)


def retry_choice(prior, form):
    try:
        choice = dict(start=float(form.get("choiceStart") or ""), end=float(form.get("choiceEnd") or ""))
    except ValueError as err:
        raise ValueError("Choose one of the candidate passages.") from err
    if choice not in prior["report"].get("candidates", []):
        raise ValueError("Choose one of the candidate passages.")
    return choice


def attempt_settings(form, song):
    start = float(form.get("start") or 0)
    end = float(form.get("end") or song["duration"])
    shift = float(form.get("shift") or 0)
    reference_sa, learner_sa = form.get("referenceSa"), form.get("learnerSa")
    if reference_sa or learner_sa:
        if not reference_sa or not learner_sa or not all(50 <= float(f) <= 1000 for f in (reference_sa, learner_sa)):
            raise ValueError("Enter both Sa frequencies between 50 and 1000 Hz.")
        shift = 12 * math.log2(float(learner_sa) / float(reference_sa))
    if not (math.isfinite(start) and math.isfinite(end) and 0 <= start < end <= song["duration"] + .01
            and end - start >= .6 and -24 <= shift <= 24):
        raise ValueError("Choose a passage of at least 0.6 seconds inside the reference and a valid key offset.")
    return start, end, shift, reference_sa, learner_sa


def coach_attempt(report, history, use_model):
    if use_model and model_slot.acquire(blocking=False):
        try:
            return coach(report, history, True)
        finally:
            model_slot.release()
    return coach(report, history, False)


def latest_attempt(conn, song_id):
    row = conn.execute("SELECT id, result FROM attempts WHERE song=? ORDER BY rowid DESC LIMIT 1", (song_id,)).fetchone()
    return tuple(row) if row else (None, None)


def save_attempt(song_id, form):
    song = get_song(song_id)
    attempt_id = form.get("previousAttemptId")
    with db() as conn:
        latest_id, latest_result = latest_attempt(conn, song_id)
    prior = json.loads(latest_result) if latest_result is not None else None
    choice = None
    if attempt_id:
        if not valid_asset(attempt_id) or attempt_id != latest_id:
            raise HTTPException(409, "The selected attempt is no longer the latest. Refresh the song and retry.")
        choice = retry_choice(prior, form)
        start, end = prior["practice"]
        shift, reference_sa, learner_sa = prior["shift"], prior["referenceSa"], prior["learnerSa"]
    else:
        start, end, shift, reference_sa, learner_sa = attempt_settings(form, song)

    # Changing the comparison key starts a new baseline, never a claim of progress.
    history = [prior["cue"]] if prior and abs(prior["shift"] - shift) < .1 else []
    probe = history[0].get("goal") if history else None
    folder_context = contextlib.nullcontext(DATA / attempt_id) if attempt_id else asset_folder()
    with folder_context as folder:
        with analysis_slot():
            if not attempt_id:
                prepare_upload(form.get("audio"), folder)
            reference = np.load(DATA / song_id / "pitch.npy")
            with timed("align", folder.name):
                take = np.load(folder / "pitch.npy")
                report = align(reference, take, shift, start, end, choice=choice, probe=probe)
        with timed("coach", folder.name):
            cue = coach_attempt(report, history, form.get("agents") == "on")
            cue["context"] = practice_context(reference, cue["start"], cue["end"], song["duration"], cue["kind"] == "clear")
        result = dict(id=folder.name, cue=cue, report=report, shift=shift, practice=[start, end],
                      referenceSa=reference_sa, learnerSa=learner_sa, progress=cue.get("progress"))
        with timed("persist_attempt", folder.name), db() as conn:
            conn.execute("BEGIN IMMEDIATE")
            if latest_attempt(conn, song_id) != (latest_id, latest_result):
                raise HTTPException(409, "Another attempt was saved. Refresh the song and retry.")
            if attempt_id:
                conn.execute("UPDATE attempts SET result=? WHERE id=?", (json.dumps(result), attempt_id))
            else:
                conn.execute("INSERT INTO attempts VALUES (?,?,?)", (folder.name, song_id, json.dumps(result)))
    return result


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(os.getenv("SUR_PORT", 8765)), proxy_headers=False)
