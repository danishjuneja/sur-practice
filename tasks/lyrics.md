# Hindi sung lyrics and word matching

Task 5 research and proposed local evaluation. Model runs and teacher-reviewed results are pending.

## Local candidates

| Method | Pilot implementation | What to watch |
| --- | --- | --- |
| Existing melody and phrasing | Use the current matcher as the control. Freeze its candidate windows and record the rank and ambiguity decision. | The lyrics reranker can only recover sections present in its candidate list. Report candidate recall separately. |
| Unprompted transcription | Start with multilingual Whisper `small` in Hindi transcription mode through `whisper.cpp` on Windows. Transcribe each take once, then use token edit distance against contiguous lyric spans in each candidate window. Test a larger checkpoint only if the first pass warrants it. | Keep the expected lyrics out of the decoder prompt. Whisper can hallucinate words and repeat text. Its published speech evaluation does not establish accuracy on Hindi singing. [Whisper model card](https://github.com/openai/whisper/blob/main/model-card.md), [whisper.cpp](https://github.com/ggml-org/whisper.cpp) |
| Hindi ASR comparator | AI4Bharat IndicConformer supports Hindi CTC and RNNT decoding on 16 kHz mono audio. It is a secondary transcription candidate if the first pass struggles. Its multilingual checkpoint is gated and its example loads custom code. | Published Hindi speech scores do not establish singing performance. The publisher now points to Indic-Transcribe as its successor. [AI4Bharat model card](https://huggingface.co/ai4bharat/indic-conformer-600m-multilingual) |
| Known-lyrics alignment | Use multilingual MMS forced alignment as a local research comparison. Compute CTC emissions once per take. Romanize each candidate span with the same uroman pipeline and compare normalized alignment scores across spans with coverage and score-margin checks. For a possible word change, compare the expected path with a deletion or an acoustically proposed alternative. | Forced paths can assign plausible spans to supplied words even when they were skipped or changed. Scores and margins need held-out calibration. MMS_FA weights are CC BY-NC 4.0. [Meta MMS alignment guide](https://github.com/facebookresearch/fairseq/blob/main/examples/mms/data_prep/README.md), [TorchAudio model documentation](https://docs.pytorch.org/audio/2.1.0/generated/torchaudio.pipelines.MMS_FA.html) |

Use a human-checked mapping of authorized lyric spans to reference section IDs. Store canonical Hindi spelling, with approved alternatives attached to individual tokens. Normalize Unicode, spacing, and punctuation consistently. Preserve meaningful lexical differences and accept teacher-approved pronunciation, spelling, and transcription variants. Treat breaths, non-word vocalizations, and cut-off boundary words as unknown for correction. Melisma, vibrato, and tempo variation are known challenges in singing transcription. [Saini and Ghosh, Interspeech 2026](https://www.isca-archive.org/interspeech_2026/saini26_interspeech.html)

## Comparison protocol

1. Use authorized solo takes from *Kahin Door* and a second Hindi film song. Include correct takes, repeated and near-identical phrases, slower takes, fast ornaments, stretched vowels, acceptable variants, deliberate substitutions or omissions, clipped starts, humming, and low-quality audio. Include cases where words distinguish a shared melody and cases where the same words recur at different timestamps.
2. Have a Hindi-speaking singer or teacher label the sung section and actual words from the audio, then confirm which deviations warrant lexical correction. Record uncertain judgments separately. Group takes by song, singer, and phrase family when splitting so retries or duplicate exports cannot leak between development and held-out data. With two songs, reserve one for a song-level holdout and report any limitation in singer coverage.
3. Compare the baseline, baseline plus transcription, and baseline plus forced alignment on the same clips, candidate windows, and section IDs. Tune minimum word coverage, score margin, and abstention on development clips only. Retain the baseline decision when lyrics provide weak evidence. Keep repeated sections tied when audio and lyrics cannot distinguish them. Include model identifiers, hardware, and cold and warm processing time in the experiment record.
4. Write one prediction CSV per method and score it against the same held-out labels with [`evaluate_lyrics.py`](../evaluate_lyrics.py). Report section ranking and coverage overall and on baseline-ambiguous clips, plus candidate recall if the matcher did not propose the correct section. Report false word corrections, confirmed corrections, and independent abstention counts on eligible word judgments. Review the actual word and timestamp of every proposed correction with the teacher so a correction on the wrong word cannot pass on the clip-level score alone.
5. Use lyrics for ranking only if ambiguous held-out matches improve without degrading confident baseline matches. Enable lexical coaching only after the separate teacher-reviewed check supports its false-correction and coverage tradeoff. Report small slice counts alongside rates.

## Running the scorer

Keep recordings, labels and predictions in the ignored data directory. Use the following CSV headers.

- Labels contain `clip,song,split,section,word_error`. Use unique clip IDs, song IDs, dev or test, a section identifier without spaces, and 1 for a confirmed error or 0 for a valid rendition. Exclude uncertain word labels from this joint evaluation.
- Predictions contain `clip,ranking,correction`. Include every test clip exactly once. Rank space-separated section IDs best first. Use 1 for a proposed correction or 0 for no correction. Leave either prediction field empty to abstain.

Run `python evaluate_lyrics.py data/labels.csv data/melody.csv data/transcription.csv data/alignment.csv`. The scorer checks song separation and counts clip-level outcomes. Check singer overlap, word locations, and ambiguous subsets separately.
