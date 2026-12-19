"""Read-only passage retrieval smoke test for every locally saved song."""
import argparse
import json
import os
import sqlite3
from collections import Counter
from contextlib import closing
from pathlib import Path

import numpy as np

from analysis_engine import DT, align


def benchmark(reference, duration, stretch):
    """Use five-second fixtures only for this test, never as a coaching rule."""
    size = round(5 / DT)
    counts = Counter()
    for left in range(0, len(reference) - size + 1, size):
        clip = reference[left:left + size]
        voiced = np.flatnonzero(np.isfinite(clip))
        if len(voiced) < 80:
            counts["sparse_skipped"] += 1
            continue
        take = clip[np.arange(0, size, 1 / stretch).astype(int)]
        report = align(reference, take, 0, 0, duration)
        counts["tested"] += 1
        counts[report["status"]] += 1
        start, end = (left + voiced[[0, -1]]) * DT
        options = report["candidates"] or [report]
        if report["trusted"] and any(abs(c["start"] - start) < .5 and abs(c["end"] - end) < .5
                                     for c in options):
            counts["source_in_results"] += 1
        if report["findings"]:
            counts["clips_with_findings"] += 1
    return dict(counts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=os.getenv("SUR_DATA", Path(__file__).parent / "data"))
    root = parser.parse_args().data.resolve()
    with closing(sqlite3.connect((root / "practice.sqlite").as_uri() + "?mode=ro", uri=True)) as db:
        for song, title, duration in db.execute("SELECT id, title, duration FROM songs"):
            contour = np.load(root / song / "pitch.npy")
            for stretch in (1, 1.35):
                print(json.dumps(dict(song=title, stretch=stretch, **benchmark(contour, duration, stretch))))
