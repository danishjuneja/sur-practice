"""Rhythm evidence from vocal entries in a resolved alignment."""

from dataclasses import dataclass

import numpy as np

MIN_COVERAGE = .6
ENTRY_GAP_FRAMES = 7
ENTRY_TOLERANCE_FRAMES = 5
MIN_SPACING_FRAMES = 15
MIN_INTERVALS = 3
OUTLIER_FACTOR = 1.7


@dataclass(frozen=True)
class EntryInterval:
    take_start: int
    take_end: int
    reference_spacing: int


def eligible_intervals(reference, take, matched):
    """Return usable entry intervals for a resolved match on the 20 ms grid."""
    voiced = np.flatnonzero(np.isfinite(reference))
    in_passage = voiced[(voiced >= matched[0]) & (voiced <= matched[-1])]
    take_voiced = np.flatnonzero(np.isfinite(take))
    mapped = matched[take_voiced]
    covered = np.unique(mapped[np.isfinite(reference[mapped])])
    if not len(in_passage) or len(covered) / len(in_passage) < MIN_COVERAGE:
        return None
    take_entries = take_voiced[np.r_[True, np.diff(take_voiced) >= ENTRY_GAP_FRAMES]]
    if len(take_entries) <= MIN_INTERVALS:
        return None

    reference_entries = voiced[np.r_[True, np.diff(voiced) >= ENTRY_GAP_FRAMES]]
    mapped_entries = matched[take_entries]
    right = np.searchsorted(reference_entries, mapped_entries).clip(max=len(reference_entries) - 1)
    left = (right - 1).clip(min=0)
    nearest_index = np.where(np.abs(mapped_entries - reference_entries[left]) <=
                             np.abs(mapped_entries - reference_entries[right]), left, right)
    nearest = reference_entries[nearest_index]
    reliable = np.abs(nearest - mapped_entries) <= ENTRY_TOLERANCE_FRAMES
    spacing = np.diff(nearest)
    adjacent = np.diff(nearest_index) == 1
    usable = reliable[:-1] & reliable[1:] & adjacent & (spacing >= MIN_SPACING_FRAMES)
    if usable.sum() < MIN_INTERVALS:
        return None
    return tuple(EntryInterval(take_entries[i], take_entries[i + 1], spacing[i])
                 for i in np.flatnonzero(usable))


def relative_rhythm(intervals):
    """Flag local spacing differences after accounting for the prevailing tempo."""
    ratios = np.array([(item.take_end - item.take_start) / item.reference_spacing for item in intervals])
    typical = np.median(ratios)
    for item, ratio in zip(intervals, ratios):
        if abs(np.log(ratio / typical)) > np.log(OUTLIER_FACTOR):
            yield item.take_start, item.take_end, "wider" if ratio > typical else "closer"


def anchored_rhythm(expected_beats, observed_entries, *, cue_time, beat_seconds):
    """Compare trusted, annotated entry matches against a recorded count-in or cue.

    Expected beats are offsets from the cue, and observed entries map those
    offsets to seconds on the same recording clock as the cue. Include only
    expected vocal entries in a continuously observed portion of the take.
    This offline prototype assumes the caller has matched the entry identities.
    """
    if cue_time is None or beat_seconds is None:
        return []
    if not np.isfinite(cue_time) or not np.isfinite(beat_seconds) or beat_seconds <= 0:
        raise ValueError("Provide a finite cue time and a positive beat duration.")

    expected = sorted(set(expected_beats))
    observed = [beat for beat in expected if beat in observed_entries]
    if not observed:
        return []

    findings = []
    for beat in expected:
        if beat not in observed_entries:
            if observed[0] < beat < observed[-1]:
                findings.append(dict(kind="skipped_beat", beat=beat))
            continue
        offset = observed_entries[beat] - (cue_time + beat * beat_seconds)
        if abs(offset) > beat_seconds * .25:
            findings.append(dict(kind="displaced_entry", beat=beat, offset_seconds=round(offset, 3)))
    return findings
