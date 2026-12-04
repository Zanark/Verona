"""Stateless, uniformly selected pronounceable names for new physical heads."""

import secrets
from collections.abc import Iterable


CONSONANTS = "bcdfghjklmnprstvwz"
VOWELS = "aeiou"


def automatic_head_name(occupied: Iterable[str]) -> str:
    radix = len(CONSONANTS) * len(VOWELS)
    blocked = set()
    for value in occupied:
        name = value.casefold()
        if len(name) != 8:
            continue
        index = 0
        for offset in range(0, 8, 2):
            consonant = CONSONANTS.find(name[offset])
            vowel = VOWELS.find(name[offset + 1])
            if consonant < 0 or vowel < 0:
                break
            index = index * radix + consonant * len(VOWELS) + vowel
        else:
            blocked.add(index)
    remaining = radix ** 4 - len(blocked)
    if not remaining:
        raise RuntimeError("The generated proper-name space is occupied; no head was created.")
    index = secrets.randbelow(remaining)
    # Unrank the available space, skipping occupied IDs without biased retries.
    for used in sorted(blocked):
        if used > index:
            break
        index += 1
    syllables = []
    for _ in range(4):
        index, syllable = divmod(index, radix)
        syllables.append(CONSONANTS[syllable // len(VOWELS)] + VOWELS[syllable % len(VOWELS)])
    return "".join(reversed(syllables)).capitalize()
