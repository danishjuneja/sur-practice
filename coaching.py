"""Two bounded local agents; models may select only from measured findings and drills."""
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
    with urllib.request.urlopen(request, timeout=150) as res:
        index = json.loads(json.load(res)["message"]["content"])["choice"]
    if type(index) is not int or not 0 <= index < count:
        raise ValueError("Unusable model choice")
    return index


def coach(report, history, use_model):
    findings = report["findings"]
    base = dict(start=report["start"], end=report["end"], mode="Analysis rules")
    if not report["trusted"] or report["ambiguous"]:
        return dict(**base, kind="uncertain", title="Choose a shorter passage",
                    detail="The match is uncertain. Select the section you sang, listen to it once, and retry.")
    if not findings:
        return dict(**base, kind="clear", title="Sing on through the phrase",
                    detail="The melody checks found no clear correction here. Keep your own tempo and connect this passage to the surrounding line.")
    recent = [dict(kind=h["kind"], start=h["start"], detail=h["detail"]) for h in history[:3]]
    idx, model_ok = 0, False
    if use_model:
        try:
            idx = choose("As the diagnostic agent, pick the most useful measured finding to address. Prefer a clear recurring pitch issue over pacing.",
                         dict(findings=findings, recent=recent), len(findings))
            model_ok = True
        except (OSError, ValueError, KeyError, TypeError):
            pass
    item = findings[idx]
    kind = item["kind"]
    if kind == "pitch":
        side = "above" if item["cents"] > 0 else "below"
        title = f"Check the pitch landing · {abs(item['cents'])} cents {side}"
        drills = ["Listen to the marked passage. Hum its landing pitch, then sing the words into that pitch.",
                  "Play the passage, pause on the ending, then echo it once on a single vowel."]
    elif kind == "transition":
        title = f"Trace the {item['direction']}ward movement"
        drills = ["Listen for the change between the first and last pitch. Hum the movement, then add the words.",
                  "Sing the two ends of the movement separately, then connect them in one breath."]
    else:
        title = "Listen to the spacing between entries"
        drills = [f"These two entries are {item['spacing']} apart relative to the rest of your take. Listen to their spacing in the line, then sing it at your own pace.",
                  "Tap your own pulse through the line. Listen for where the next entry falls within it."]
    last = history[0] if history else {}
    recurring = last.get("kind") == kind and abs(last.get("start", -1000) - item["start"]) < 1.5
    drill = int(recurring and last.get("detail") == drills[0])
    if model_ok:
        try:
            drill = choose("As the singing teacher choose the next exercise. If a learner has repeated a problem, prefer a different exercise.",
                           dict(finding=item, previous=recent, exercises=drills), len(drills))
            base["mode"] = "Local diagnostic + teacher · " + MODEL
        except (OSError, ValueError, KeyError, TypeError):
            base["mode"] = "Local diagnosis · rule-based exercise"
    base.update(start=item["start"], end=item["end"], kind=kind, title=title, detail=drills[drill])
    return base
