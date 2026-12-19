"""Score offline passage rankings and word flags on the same held-out clips."""
import argparse
import csv
import json
from pathlib import Path


def read_rows(path, columns):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not columns.issubset(reader.fieldnames or []):
            raise ValueError(f"{path} needs {sorted(columns)}")
        result = {}
        for row in reader:
            if any(row[key] is None for key in columns):
                raise ValueError(f"Incomplete row in {path}")
            clip = row["clip"].strip()
            if not clip or clip in result:
                raise ValueError(f"Missing or duplicate clip in {path}")
            result[clip] = {key: row[key].strip() for key in columns}
        return result


def score(labels, predictions):
    held = {k: v for k, v in labels.items() if v["split"] == "test"}
    if not held or set(held) != set(predictions):
        raise ValueError("Supply one prediction per test clip, including explicit abstentions.")
    if any(v["split"] not in {"dev", "test"} or not v["song"] or not v["section"]
           or v["word_error"] not in {"0", "1"} for v in labels.values()):
        raise ValueError("Invalid label, song or split.")
    if {v["song"] for v in held.values()} & {v["song"] for v in labels.values() if v["split"] == "dev"}:
        raise ValueError("Keep songs disjoint between development and test.")
    top1 = top3 = missing = false = clean = caught = skipped = 0
    for clip, label in held.items():
        prediction = predictions[clip]
        ranking = prediction["ranking"].split()
        flag = prediction["correction"]
        if flag not in {"", "0", "1"} or len(set(ranking)) != len(ranking):
            raise ValueError(f"Invalid prediction for {clip}")
        missing += not ranking
        top1 += label["section"] in ranking[:1]
        top3 += label["section"] in ranking[:3]
        skipped += not flag
        clean += label["word_error"] == "0"
        false += flag == "1" and label["word_error"] == "0"
        caught += flag == "1" and label["word_error"] == "1"
    return dict(clips=len(held), correct_top1=top1, correct_top3=top3, section_abstentions=missing,
                clean_clips=clean, false_word_flags=false, error_clips=len(held)-clean,
                detected_errors=caught, word_abstentions=skipped)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("labels")
    parser.add_argument("predictions", nargs="+")
    args = parser.parse_args()
    labels = read_rows(args.labels, {"clip", "song", "split", "section", "word_error"})
    for path in args.predictions:
        print(path, json.dumps(score(labels, read_rows(path, {"clip", "ranking", "correction"}))))
