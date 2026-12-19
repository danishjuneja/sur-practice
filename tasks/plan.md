# Sur practice · Day 1 plan

**Status:** Local pilot approved. Hosted multi-user deployment is deferred.

## Practice experience

Each song has one active coaching cue, **Listen**, and **Record again**. A new take replaces the active cue. Previous recordings and technical measurements are available under **History**. Returning to the song restores the active goal and its practice passage.

The first milestone is one end-to-end session. Start a line anywhere in the song, get a plain-language cue, retry it, and sing the longer line at your own pace. The tutor should recover the passage, assess the same goal on comparable evidence, and tell you what to do next.

## Architecture

- **Next.js App Router with TypeScript** owns the studio interface. Browser-side components handle microphone capture, playback, and recording state. Verify same-origin forwarding of the existing audio and API routes, including multipart uploads, byte-range requests for seeking, and long analysis requests.
- **FastAPI and Python** own audio preparation, analysis, coaching, and persistence. Use one request per take, bounded CPU work outside the event loop, and one optional local model choice with a rules fallback. Keep the existing data directory and make any session-state additions compatible with saved takes. Establish parity with the current studio before switching entry points.
- **One lesson orchestrator** owns the learning goal and chooses the next action after an attempt. Passage matching, audio quality, diagnosis, and progress checks are bounded tasks with structured evidence. Start with deterministic measurements and bounded model choices. Give a task its own agent when a comparison shows that the model improves its decisions.
- **Persist the goal** with its reference passage, issue, last comparable evidence, exercise shown, and current next action. A shifted passage, poor signal, or a missing finding without comparable coverage leaves the goal unverified. If repeated complete attempts stall, change the exercise. If the learner improves, try the passage in context.

## Passage matching

Search the reference by melodic contour and use the assigned passage as a hint. Permit a different or longer region when the take supports it. Compare pauses and phrase or syllable breaks as a second signal. Test recognized sung words as a third signal after the lyrics research, including cases where words distinguish passages that share a melody.

Keep the possible outcomes distinct. A confident match proceeds to diagnosis. A close tie offers playable candidates. A clear but unfamiliar take lets the singer choose a passage or retry after listening. Weak recording quality gets specific recording advice. Poor intonation on its own gives no basis for a microphone warning.

## Research and tool gates

### Hindi sung words

Compare general transcription with alignment to known lyrics using a small, authorized set of Hindi film phrases. Include stretched vowels, fast ornaments, near-identical lines, deliberately changed words, skipped words, and acceptable pronunciation differences. Measure section ranking and false lexical corrections separately. Enable lyrics as a matching signal only after it improves ambiguous matches on held-out material. Enable correction only after a separate teacher-reviewed check supports it. Evaluate transcription abstention alongside accuracy. [Interspeech singing assessment study](https://www.isca-archive.org/interspeech_2026/saini26_interspeech.html)

### Beat analysis

Before calling a beat tool, estimate confidently aligned coverage and usable timing landmarks. Base eligibility on musical evidence such as multiple beat intervals and a trustworthy timing reference. Absolute early or late entry needs a shared cue, backing track, or count-in. For a free-tempo solo take, limit feedback to relative timing when the evidence supports it. Check uniform tempo changes, localized rushing, skipped beats, and false triggers on short drills.

### Spoken and Hindi feedback

Once the text loop works, compare short plain-language English and Hindi cues and optional playback of those same cues. Test cue comprehension, whether the learner knows what to sing next, and whether spoken playback helps them retry. Keep a visible text cue and a way to replay it. Treat a fully voice-led screen as a separate decision after the trial.

## Verification and scope

- First checkpoint uses the existing *Kahin Door* reference and another song with no per-song setup. Include a longer take and a retry of a repeated phrase.
- Second checkpoint checks whether the tutor picks a useful cue, keeps an unresolved goal, changes a stalled drill, and advances an improved passage while allowing expressive tempo.
- Track match ambiguity, false corrections, cue usefulness, and return-to-song behavior. A single learner can surface failures in the workflow. Broader teaching effectiveness requires more learners.
- Keep the pilot local and single-user. Review processing time before changing how work is scheduled or adding services.

See [the task queue](todo.md) for ordering and acceptance checks.
