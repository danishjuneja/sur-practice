# Pilot recordings

Use original isolated lead vocals as separate reference tracks. Preserve timing, pauses and repeated lines. Keep the learner and teacher recordings separate. These targets guide testing only. They do not configure the matcher.

| Order | Song | Film | Singer | Test |
| --- | --- | --- | --- | --- |
| 1 | Kahin Door Jab Din Dhal Jaye | Anand | Mukesh | Sustained landing, climb, variation on the second repeat |
| 2 | Papa Kehte Hain | Qayamat Se Qayamat Tak | Udit Narayan | Refrain after the spoken intro, timing with a shared cue |
| 3 | Kaisi Paheli Zindagani | Parineeta | Sunidhi Chauhan | Descending slide and its landing |
| 4 | Ajeeb Dastan Hai Yeh | Dil Apna Aur Preet Parai | Lata Mangeshkar | Local rushing |
| 5 | Yeh Shaam Mastani | Kati Patang | Kishore Kumar | Smooth pitch transitions |
| 6 | Kal Ho Naa Ho | Kal Ho Naa Ho | Sonu Nigam | Carry a corrected interval into the whole line |
| 7 | Saibo | Shor in the City | Shreya Ghoshal and Tochi Raina | Soft entry, one lead at a time |
| 8 | Lag Ja Gale | Woh Kaun Thi? | Lata Mangeshkar | Expressive timing and melodic landmarks |
| 9 | Abhi Mujh Mein Kahin | Agneepath | Sonu Nigam | Arrival versus drift on a hold |
| 10 | Raina Beeti Jaye | Amar Prem | Lata Mangeshkar | Abstention on uncertain ornaments |

Use the first three for the initial pass. Evaluate reference excerpts, tempo changes and repeat selection separately from teacher-reviewed learner attempts. An excerpt matched to its own source only tests retrieval.

Run `python check_retrieval.py` to check all prepared references without saving any takes. It searches the entire song for five-second excerpts at their original pace and with 35% more time. Each result counts a hit when both voiced boundaries fall within half a second of the original, including any repeat choices. Sparse windows are skipped. These are synthetic contour checks, separate from recording quality or teaching effectiveness.
