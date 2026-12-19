"""Local reference preparation and evidence for the coaching agents."""
import os
import subprocess
import warnings
from functools import lru_cache
from pathlib import Path

import imageio_ffmpeg
import librosa
import numpy as np
from scipy.io import wavfile
from scipy.spatial.distance import cdist

SR = 16000
HOP = 320
DT = HOP / SR
MAX_SECONDS = 360


def decode(path, mixed=False):
    rate, channels = (44100, 2) if mixed else (SR, 1)
    cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-nostdin", "-v", "error",
           "-protocol_whitelist", "file,pipe", "-i", str(path), "-map", "0:a:0", "-t", str(MAX_SECONDS + 1),
           "-ar", str(rate), "-ac", str(channels), "-f", "f32le", "pipe:1"]
    try:
        result = subprocess.run(cmd, capture_output=True, timeout=100)
    except subprocess.TimeoutExpired as exc:
        raise ValueError("Audio decoding timed out. Try a shorter excerpt.") from exc
    if result.returncode:
        raise ValueError("Could not decode this audio file.")
    samples = np.frombuffer(result.stdout, dtype="<f4").reshape(-1, channels).T
    if not 1 <= samples.shape[1] / rate <= MAX_SECONDS:
        raise ValueError("Use a recording between 1 second and 6 minutes.")
    if mixed:
        samples = librosa.resample(extract_voice(samples), orig_sr=rate, target_sr=SR)
    return np.ascontiguousarray(samples.reshape(-1), dtype=np.float32)


@lru_cache(maxsize=1)
def separator():
    import onnxruntime as ort
    default = Path(os.getenv("LOCALAPPDATA", ".")) / "Programs/Ultimate Vocal Remover/models/MDX_Net_Models/UVR-MDX-NET-Inst_HQ_3.onnx"
    path = Path(os.getenv("SUR_MDX_MODEL", str(default)))
    if not path.is_file():
        raise ValueError("Mixed audio needs the UVR-MDX-NET-Inst_HQ_3 model. Choose solo vocal or configure SUR_MDX_MODEL.")
    options = ort.SessionOptions()
    options.intra_op_num_threads = 4
    return ort.InferenceSession(str(path), options, providers=["CPUExecutionProvider"])


def extract_voice(stereo):
    # This UVR checkpoint predicts accompaniment. Subtract it to recover voice.
    model = separator()
    n_fft, hop, frames, bins = 6144, 1024, 256, 3072
    size, margin = (frames - 1) * hop, 12 * hop
    step = size - 2 * margin
    length = stereo.shape[1]
    padded = np.pad(stereo, ((0, 0), (margin, size)))
    pieces = []
    for start in range(0, length, step):
        window = padded[:, start:start + size]
        spec = librosa.stft(window, n_fft=n_fft, hop_length=hop)
        packed = np.stack((spec.real, spec.imag), axis=1).reshape(1, 4, bins + 1, frames)
        x = packed[:, :, :bins].copy()
        x[:, :, :3] = 0
        output = model.run(None, {model.get_inputs()[0].name: x})[0][0]
        spectrum = np.pad(output[::2] + 1j * output[1::2], ((0, 0), (0, 1), (0, 0)))
        backing = librosa.istft(spectrum, hop_length=hop, n_fft=n_fft, length=size)
        pieces.append((window - 1.022 * backing)[:, margin:margin + step].mean(axis=0))
    return np.concatenate(pieces)[:length]


def prepare(path, folder, mixed=False):
    samples = decode(path, mixed)
    if np.max(np.abs(samples)) < 0.001:
        raise ValueError("The recording appears silent.")
    freq, voiced, _ = librosa.pyin(samples, fmin=65, fmax=1200, sr=SR, frame_length=1024,
                                   hop_length=HOP, resolution=0.2)
    midi = np.full(len(freq), np.nan, dtype=np.float32)
    valid = voiced & np.isfinite(freq)
    midi[valid] = librosa.hz_to_midi(freq[valid])
    if valid.sum() * DT < 0.5:
        raise ValueError("Too little clear pitched voice. Try a closer, cleaner recording.")
    np.save(folder / "pitch.npy", midi)
    wavfile.write(folder / "voice.wav", SR, (np.clip(samples, -1, 1) * 32767).astype("int16"))
    return round(samples.size / SR, 2)


def practice_context(reference, start, end, duration, advance=False):
    """Find surrounding sung phrases using gaps in this reference's voiced track."""
    voiced = np.flatnonzero(np.isfinite(reference))
    if not len(voiced):
        return [start, end]
    gaps = np.diff(voiced) - 1
    pauses = gaps[gaps > 0]
    threshold = max(8, np.quantile(pauses, .7)) if len(pauses) else 8
    boundaries = (voiced[:-1][gaps >= threshold] + 1 + gaps[gaps >= threshold] / 2) * DT
    edges = np.r_[0., boundaries[(boundaries > 0) & (boundaries < duration)], duration]
    left = min(len(edges)-2, max(0, np.searchsorted(edges, start, side="right")-1))
    right = min(len(edges)-1, max(left+1, np.searchsorted(edges, end)))
    if advance:
        if right < len(edges)-1:
            right += 1
        elif left > 0:
            left -= 1
    return [round(float(edges[left]), 2), round(float(edges[right]), 2)]


def probe_alignment(reference, take, matched, probe):
    """Measure a prior goal only when this take covers its reference evidence."""
    left = max(0, round(probe["start"] / DT))
    right = min(len(reference), round(probe["end"] / DT))
    voiced = np.flatnonzero(np.isfinite(reference[left:right])) + left
    valid = np.isfinite(take) & np.isin(matched, voiced)
    covered = np.unique(matched[valid])
    if len(voiced) < 12 or len(covered) / len(voiced) < .6:
        return None
    coverage = round(len(covered) / len(voiced), 2)
    if probe["kind"] == "pitch":
        cents = (take[valid] - reference[matched[valid]]) * 100
        return dict(coverage=coverage, median_cents=round(float(np.median(np.abs(cents)))),
                    signed_cents=round(float(np.median(cents))))
    if probe["kind"] == "transition":
        edge_size = max(5, len(voiced) // 4)
        first = valid & (matched <= voiced[edge_size - 1])
        last = valid & (matched >= voiced[-edge_size])
        if len(np.unique(matched[first])) < 3 or len(np.unique(matched[last])) < 3:
            return None
        ref_move = np.median(reference[voiced[-edge_size:]]) - np.median(reference[voiced[:edge_size]])
        take_move = np.median(take[last]) - np.median(take[first])
        if abs(ref_move) >= 1.5:
            return dict(coverage=coverage, movement_ok=bool(.45 <= take_move / ref_move <= 1.75))
    return None


def align(reference, take, shift, start, end, *, choice=None, probe=None):
    """Search the full reference. The practice region orders closely tied choices."""
    target = reference
    take = take - shift
    rv, tv = np.flatnonzero(np.isfinite(target)), np.flatnonzero(np.isfinite(take))
    report = dict(start=start, end=end, trusted=False, ambiguous=False, findings=[],
                  median_cents=None, status="unusable", candidates=[], probe=None)
    if len(rv) < 18 or len(tv) < 18:
        return report
    # Coarse subsequence alignment bounds CPU and memory even for full tracks.
    # Retain the original 20 ms contours for the measurements below.
    stride = max(2, int(np.ceil(max(len(take), len(target)) / 1800)))
    def grid(arr):
        padded = np.pad(arr, (0, (-len(arr)) % stride), constant_values=np.nan)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            return np.nanmedian(padded.reshape(-1, stride), axis=1)
    lo, hi = tv[0], tv[-1] + 1
    a, b = grid(take[lo:hi]), grid(target)
    cost = cdist(np.nan_to_num(a)[:, None], np.nan_to_num(b)[:, None], metric="cityblock")
    cost = np.minimum(cost, 7)
    cost[np.isnan(a)[:, None] ^ np.isnan(b)] = 4
    cost[np.isnan(a)[:, None] & np.isnan(b)] = 0.2
    accum, steps = librosa.sequence.dtw(C=cost, subseq=True, backtrack=False, return_steps=True,
                                        weights_add=np.array([0., 0.65, 0.65]))
    sample_idx = np.arange(lo, hi)
    scores = accum[-1] / len(a)
    # A local minimum represents one plausible ending. Inspect the lowest-cost
    # ones and discard nearby variants with substantially overlapping passages.
    minima = np.flatnonzero((scores <= np.r_[np.inf, scores[:-1]]) &
                            (scores < np.r_[scores[1:], np.inf]))
    ranked = sorted(minima, key=lambda index: scores[index])
    matches = []
    for endpoint in ranked[:32]:
        if matches and scores[endpoint] > matches[0][0] + .12:
            break
        path = librosa.sequence.dtw_backtracking(steps, subseq=True, start=endpoint)[::-1]
        ai, first = np.unique(path[:, 0], return_index=True)
        bj = np.array([np.median(g) for g in np.split(path[:, 1], first[1:])])
        matched = np.rint(np.interp(sample_idx, lo + ai * stride, bj * stride)).astype(int)
        matched = matched.clip(0, len(target) - 1)
        left, right = int(matched[0]), int(matched[-1]) + 1
        span = (right - left) / len(sample_idx)
        if not .45 <= span <= 2.2:
            continue
        if any(min(right, old[-1] + 1) - max(left, old[0]) >=
               .5 * min(right - left, old[-1] + 1 - old[0]) for _, _, old, _ in matches):
            continue
        delta = (take[sample_idx] - target[matched]) * 100
        usable = np.isfinite(delta)
        if usable.sum() < 20 or usable.sum() / len(tv) < .6:
            continue
        median = float(np.median(np.abs(delta[usable])))
        if median >= 300:
            continue
        passage = dict(start=round(left * DT, 2), end=round(right * DT, 2))
        matches.append((scores[endpoint], passage, matched, median))

    report["status"] = "unmatched"
    if not matches:
        return report
    matches.sort(key=lambda item: max(0, start - item[1]["end"], item[1]["start"] - end))
    if choice is None and len(matches) > 1:
        report.update(matches[0][1], status="ambiguous", ambiguous=True, trusted=True,
                      candidates=[item[1] for item in matches[:4]], median_cents=round(matches[0][3]))
        return report
    if choice is not None:
        selected = next((item for item in matches if item[1] == choice), None)
        if selected is None:
            raise ValueError("Choose one of the suggested passages.")
    else:
        selected = matches[0]
    _, passage, matched, median = selected
    delta = (take[sample_idx] - target[matched]) * 100
    report.update(passage, status="matched", trusted=True, median_cents=round(median))
    if probe is not None:
        report["probe"] = probe_alignment(target, take[sample_idx], matched, probe)
    findings = []
    def evidence(kind, i, j, **details):
        return dict(kind=kind, start=round(int(matched[i]) * DT, 2),
                    end=round((int(matched[j]) + 1) * DT, 2), **details)
    for i in range(0, len(delta) - 19, 10):
        j = i + 19
        err = delta[i:j + 1]
        if np.isfinite(err).sum() < 15 or matched[j] - matched[i] < 6:
            continue
        median = float(np.nanmedian(err))
        pitches = target[matched[i:j + 1]][np.isfinite(err)]
        if np.isfinite(target[matched[i]:matched[j] + 1]).sum() < 12:
            continue
        steady = np.ptp(np.percentile(pitches, [10, 90])) <= .65
        if steady and abs(median) >= 55 and np.nanmedian(np.abs(err - median)) < 50:
            findings.append(evidence("pitch", i, j, cents=round(median)))
        ref_window = target[matched[i:j+1]]
        take_window = take[lo+i:lo+j+1]
        if (np.isfinite(err[:5]).sum() < 4 or np.isfinite(err[-5:]).sum() < 4
                or (np.abs(err) >= 60).sum() < 6):
            continue
        rmove = np.nanmedian(ref_window[-5:]) - np.nanmedian(ref_window[:5])
        tmove = np.nanmedian(take_window[-5:]) - np.nanmedian(take_window[:5])
        if abs(rmove) >= 1.5 and abs(tmove) < abs(rmove) * .45:
            findings.append(evidence("transition", i, j, direction="up" if rmove > 0 else "down"))
    # Compare spacing between distinct vocal entries against the singer's own
    # prevailing pace. Sparse landmarks provide no basis for a rhythm cue.
    entries = np.flatnonzero(np.diff(tv) >= 7) + 1
    starts = np.r_[0, tv[entries] - lo]
    if len(starts) >= 4:
        ref_starts = matched[starts]
        ref_entries = np.r_[rv[0], rv[1:][np.diff(rv) >= 7]]
        nearest = np.array([ref_entries[np.argmin(abs(ref_entries - v))] for v in ref_starts])
        spacing = np.diff(nearest)
        reliable = (abs(nearest-ref_starts) <= 5)
        ok = reliable[:-1] & reliable[1:] & (spacing >= 15)
        if ok.sum() >= 3:
            ratios = np.diff(starts)[ok] / spacing[ok]
            typical = np.median(ratios)
            for pos, ratio in zip(np.flatnonzero(ok), ratios):
                if abs(np.log(ratio/typical)) > np.log(1.7):
                    findings.append(evidence("rhythm", starts[pos], starts[pos+1],
                                             spacing="wider" if ratio > typical else "closer"))
    findings.sort(key=lambda f: (-abs(f.get("cents", 0)), f["start"]))
    distinct = []
    for item in findings:
        if any(x["kind"] == item["kind"] and abs(x["start"] - item["start"]) < 0.65 for x in distinct):
            continue
        distinct.append(item)
    # A mapped reference interval may include extra frames at either end
    # of a DTW plateau. Prefer a repeated local finding over a wider median.
    if report["probe"]:
        for item in findings:
            overlap = min(item["end"], probe["end"]) - max(item["start"], probe["start"])
            if item["kind"] != probe["kind"] or overlap < .5 * (probe["end"] - probe["start"]):
                continue
            if item["kind"] == "pitch":
                report["probe"].update(median_cents=abs(item["cents"]), signed_cents=item["cents"])
            else:
                report["probe"]["movement_ok"] = False
            break
    report["findings"] = distinct[:8]
    return report
