"""One song lesson at a time. Only exercise selection may use a model."""
import json
import os
import urllib.request

MODEL = os.getenv("SUR_MODEL", "qwen2:7b")


def choose(role, context, count):
    schema = {"type":"object", "properties":{"choice":{"type":"integer","enum":list(range(count))}},
              "required":["choice"]}
    prompt = dict(model=MODEL, stream=False, format=schema, options={"temperature": 0, "num_ctx":1024, "num_predict": 32},
                  messages=[dict(role="system", content=role + ' Reply with one JSON object {"choice": integer}, zero based.'),
                            dict(role="user", content=json.dumps(context))])
    request = urllib.request.Request("http://127.0.0.1:11434/api/chat", json.dumps(prompt).encode(),
                                     {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=2) as res:
        index = json.loads(json.load(res)["message"]["content"])["choice"]
    if type(index) is not int or not 0 <= index < count:
        raise ValueError("Unusable model choice")
    return index


DRILLS = {
    "pitch": [
        "Listen to the marked note. Hum it once, then sing the words into that note.",
        "Pause just before the marked note. Echo it on an open vowel, then add the previous word.",
    ],
    "transition": [
        "Hum the move between the two notes, then sing it with the words.",
        "Sing the two ends separately. Now connect them in one breath.",
    ],
    "rhythm": [
        "Tap your own pulse through the line. Listen for where the next phrase comes in.",
        "Speak the words in time with the reference, then sing them at your own pace.",
    ],
}


def evaluate(goal, report):
    """Assess only the target, even if the new take covers a longer phrase."""
    if not report["trusted"] or report["ambiguous"]:
        return "unknown"
    probe = report.get("probe")
    if not probe or probe["coverage"] < .75:
        return "unknown"
    if goal["kind"] == "transition":
        if probe.get("movement_ok") is None:
            return "unknown"
        return "resolved" if probe["movement_ok"] else "retry"
    error = probe["median_cents"]
    if error < 55:
        return "resolved"
    return "closer" if error <= goal["error"] - 15 else "retry"


def coach(report, history, use_model):
    previous = history[0].get("goal") if history else None
    cue = dict(start=report["start"], end=report["end"], mode="Analysis rules", goal=previous)
    if not report["trusted"] or report["ambiguous"]:
        cue_id, title, detail = {
            "unusable": ("recording", "Try a clearer recording", "Move closer to the microphone and sing the line again."),
            "ambiguous": ("repeat", "Which repeat did you sing?", "Listen to the matches and choose your line."),
        }.get(report.get("status"), ("unplaced", "I couldn't place this line", "Listen to the reference and try adding a few words on either side."))
        return dict(cue, kind="uncertain", cue_id=cue_id, title=title, detail=detail)

    if previous:
        cue.update(start=previous["start"], end=previous["end"])
        outcome = evaluate(previous, report)
        if outcome == "unknown":
            return dict(cue, kind="retry", cue_id="include", title="Include the marked part",
                        detail="I couldn't check the last exercise. Sing through the marked part with a little of the line on either side.")
        if outcome == "resolved":
            return dict(cue, kind="clear", cue_id="connect", progress_id="reached" if previous["kind"] == "pitch" else "moved",
                        goal=None, title="Connect it to the next phrase",
                        detail="That part came through. Sing the longer line at your own pace.",
                        progress="You reached the note." if previous["kind"] == "pitch" else "You made the move between notes.")
        item = previous["finding"]
        if outcome == "closer":
            cue["progress"] = "You're closer to the note. Keep that movement."
            cue["progress_id"] = "closer"
    elif report["findings"]:
        item = min(report["findings"], key=lambda f: ("pitch", "transition", "rhythm").index(f["kind"]))
    else:
        return dict(cue, kind="clear", cue_id="continue", title="Sing on through the phrase",
                    detail="Keep your own tempo and connect this passage to the surrounding line.")

    kind = item["kind"]
    drills = DRILLS[kind]
    drill = 0
    if previous:
        drill = previous["drill"] if outcome == "closer" else 1 - previous["drill"]
    elif use_model:
        try:
            drill = choose("Choose one singing exercise for this measured finding.",
                           dict(finding=item, exercises=drills), len(drills))
            cue["mode"] = "Local teacher · " + MODEL
        except (OSError, ValueError, KeyError, TypeError, IndexError):
            pass
    if kind == "pitch":
        # Direction from the latest take may have flipped across the target.
        signed = item["cents"] if not previous else report["probe"].get("signed_cents")
        cue_id, title = ("match", "Match the marked note") if signed is None else (
            ("lower", "Land a little lower") if signed > 0 else ("higher", "Land a little higher"))
    elif kind == "transition":
        cue_id, title = ("rise", "Follow the rise") if item["direction"] == "up" else ("fall", "Follow the fall")
    else:
        cue_id, title = "spacing", "Listen to the spacing between phrases"
    if kind != "rhythm":
        cue["goal"] = dict(kind=kind, start=item["start"], end=item["end"], finding=item,
                           drill=drill, error=report["probe"]["median_cents"] if previous and kind == "pitch"
                           else abs(item.get("cents", 0)))
    return dict(cue, start=item["start"], end=item["end"], kind=kind,
                cue_id=cue_id, drill_id=f"{kind}-{drill}", title=title, detail=drills[drill])
