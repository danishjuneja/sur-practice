# Sur practice · Day 1 work queue

Local pilot built. Next checkpoint requires singer review and a second film song. See [the plan](plan.md) and [ten-song recording list](songs.md).

## First milestone

- [x] **1. Establish a baseline.** See [baseline](baseline.md) for the synthetic second melody and remaining live checks. Capture expected outcomes for a correct short take, an off-pitch take, a repeated phrase, and a longer slower take. **Verify:** Record the current results on the existing reference and a second song without custom setup. Run the existing Python suite.
- [x] **1b. Move to FastAPI.** Preserve saved sessions and audio seeking. Bound CPU work and time the analysis stages.
- [x] **2. Locate the passage and handle uncertainty.** Use melody plus pause and phrasing evidence, with the prior practice region as a hint. **Verify:** Two plausible repeats give a choice, a longer take can match past the selected region, and clear off-pitch audio gets different guidance from unusable audio. Depends on 1.
- [x] **3. Port the practice screen to Next.js.** Use one active cue, **Record again**, and collapsed history. **Verify:** Existing audio and history load, upload and microphone takes work, replay seeks within a passage, and refresh restores the song. Keep the current studio usable until these checks pass. Depends on 2 for the new matching states.
- [x] **4. Track one goal across retries.** Give the orchestrator responsibility for reassessment, changing the drill, and expanding context. **Verify:** Comparable improvement advances the exercise. A different passage or unreliable take gives the learner a way to retry. A stalled goal receives a different drill. Depends on 2–3.
- [ ] **Pilot checkpoint.** With two songs, run a first take, a short retry, a longer rendition, and a return visit. Review feedback against a singer’s judgment and agree on what to refine before expanding the toolset. This checkpoint tests melody and phrasing. The three-signal matcher also requires task 5 to qualify sung words.

## Follow-up experiments

- [ ] **5. Research Hindi lyrics and word matching.** [Research and the offline scorer](lyrics.md) are ready. Compare transcription and known-lyrics alignment on labeled clips. **Verify:** Report section ranking, false word corrections, and abstentions on held-out takes. Add word-assisted matching or lyric correction only after the corresponding evaluation. Depends on 1.
- [x] **6. Establish beat analysis eligibility.** Use matched musical coverage, landmark quality, and timing reference. **Verify:** A take with insufficient musical coverage or an uncertain match skips the beat tool. A sufficiently covered passage with usable timing reaches it. Depends on 2.
- [x] **7. Prototype eligible beat feedback.** Relative spacing is live for eligible passages. Anchored entry timing is an offline prototype using a supplied count-in and annotated entries. **Verify:** Slower uniform tempo is accepted, and deliberate skipped beats and displaced entries are tested separately. Depends on 6.
- [ ] **8. Try Hindi and spoken cues.** English and Hindi text and optional on-device playback are implemented. Compare comprehension with the singer. Earlier cues without translation IDs stay in English. **Verify:** The learner can understand and act on the next step and can replay the cue. Depends on 4.

## Architecture docs follow-up

- [ ] After the architecture changes, keep a docs refresh pending until the user asks for it. Update `README.md` and `docs/architecture.excalidraw` together, then re-export `docs/architecture.svg`.
