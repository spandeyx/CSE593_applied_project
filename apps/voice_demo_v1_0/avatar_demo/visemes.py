# ruff: noqa: RUF001, RUF003  - the phoneme symbols are IPA letters on purpose
"""Mouth shapes for the talking head (demo-owned; added 2026-12-06).

Kokoro predicts how long each phoneme lasts and reports, for every word, its phonemes (misaki's
American English set) and its start and end time in the audio. This module turns those into the
two timing tracks the page's TalkingHead player accepts (`speakAudio`):

- words: each word with its start time and duration, in milliseconds;
- visemes: Oculus mouth shapes ("PP", "aa", ...) with start times and durations, in milliseconds.

The word's span is shared among its mouth shapes by weight (vowels longer than consonants), so the
lips follow the voice that is actually played rather than an estimate from the spelling. Kokoro's
per-phoneme durations are not exposed per token, so the split inside a word is an approximation;
the word boundaries themselves come from the model.

Oculus viseme reference: https://developers.meta.com/horizon/documentation/unity/audio-ovrlipsync-viseme-reference/
misaki phoneme set: https://github.com/hexgrad/misaki/blob/main/EN_PHONES.md
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

# One misaki phoneme -> one or more Oculus visemes. Diphthongs are single symbols in misaki
# (A = "eɪ", I = "aɪ", W = "aʊ", Y = "ɔɪ", O = "oʊ") and open and then close the mouth.
_CONSONANTS: dict[str, str] = {
    "p": "PP", "b": "PP", "m": "PP",
    "f": "FF", "v": "FF",
    "θ": "TH", "ð": "TH",
    "t": "DD", "d": "DD", "ɾ": "DD", "T": "DD",  # T: misaki's flap ("Sparta" spˈɑɹTə)
    "k": "kk", "ɡ": "kk", "g": "kk", "ŋ": "kk",
    "ʃ": "CH", "ʒ": "CH", "ʧ": "CH", "ʤ": "CH",
    "s": "SS", "z": "SS",
    "n": "nn", "l": "nn",
    "ɹ": "RR", "r": "RR",
    "w": "U", "j": "I",
}  # fmt: skip
_VOWELS: dict[str, tuple[str, ...]] = {
    "ɑ": ("aa",), "æ": ("aa",), "a": ("aa",), "ɐ": ("aa",), "ʌ": ("aa",),
    "ə": ("E",), "ᵊ": ("E",), "ɚ": ("E", "RR"), "ɜ": ("E",), "ɛ": ("E",), "e": ("E",),
    "ɪ": ("I",), "i": ("I",), "ᵻ": ("I",),
    "ʊ": ("U",), "u": ("U",),
    "ɔ": ("O",), "o": ("O",),
    "A": ("E", "I"), "I": ("aa", "I"), "W": ("aa", "U"), "Y": ("O", "I"), "O": ("O", "U"),
}  # fmt: skip
_IGNORED = set("ˈˌːʔh ")  # stress and length marks; a glottal stop or "h" keeps the previous shape
VOWEL_WEIGHT = 2.0
CONSONANT_WEIGHT = 1.0
MAX_SHAPE_MS = 400.0  # a held vowel at a pause is not one long open mouth


def phonemes_to_visemes(phonemes: str) -> list[tuple[str, float]]:
    """Oculus visemes for one word's misaki phonemes, each with a relative weight."""
    out: list[tuple[str, float]] = []
    for ch in phonemes:
        if ch in _IGNORED:
            continue
        if ch in _VOWELS:
            parts = _VOWELS[ch]
            out.extend((v, VOWEL_WEIGHT / len(parts) * (1.5 if len(parts) > 1 else 1.0)) for v in parts)
        elif ch in _CONSONANTS:
            out.append((_CONSONANTS[ch], CONSONANT_WEIGHT))
    return out


@dataclass
class Timing:
    """Word and mouth-shape tracks for one spoken sentence (all times in milliseconds)."""

    words: list[str] = field(default_factory=list)
    wtimes: list[float] = field(default_factory=list)
    wdurations: list[float] = field(default_factory=list)
    visemes: list[str] = field(default_factory=list)
    vtimes: list[float] = field(default_factory=list)
    vdurations: list[float] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        r = lambda xs: [round(x, 1) for x in xs]  # noqa: E731 - local shorthand
        return {
            "words": self.words,
            "wtimes": r(self.wtimes),
            "wdurations": r(self.wdurations),
            "visemes": self.visemes,
            "vtimes": r(self.vtimes),
            "vdurations": r(self.vdurations),
        }


def add_word(timing: Timing, text: str, phonemes: str, start_s: float, end_s: float) -> None:
    """Append one word (times in seconds from the start of the sentence's audio)."""
    start, end = 1000.0 * start_s, 1000.0 * end_s
    if end <= start:
        return
    shapes = phonemes_to_visemes(phonemes or "")
    if not shapes:  # punctuation: a pause, the mouth closes on its own
        return
    timing.words.append(text)
    timing.wtimes.append(start)
    timing.wdurations.append(end - start)
    total = sum(w for _, w in shapes)
    t = start
    for viseme, weight in shapes:
        d = (end - start) * weight / total
        timing.visemes.append(viseme)
        timing.vtimes.append(t)
        timing.vdurations.append(min(d, MAX_SHAPE_MS))
        t += d
