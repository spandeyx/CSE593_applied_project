"""Exploratory measures (NOT pre-registered; added after the development runs, 2026-12-07 UTC).

  python copies.py RESULT.json [RESULT2.json ...]

- long copies: answers (memory questions excluded) whose longest word-for-word run shared with an earlier
  answer of the same conversation is at least 8 (or 12) words; the longest such run;
- glued words: words that are not in /usr/share/dict/words but split into two dictionary words (a side
  effect the repeat guard can cause, "cantake"); common compounds and names seen in the runs are listed
  as known and not counted.
"""

import json
import re
import sys

from metrics import words

KNOWN = {"database", "databases", "firefighter", "nicias", "shared", "refused", "enforcing", "acknowledging",
         "counterexample", "violated", "managed", "sharing",
         "boundaries", "anymore"}  # read in the answers: real words missing from the dictionary
SUFFIXES = ("s", "es", "ed", "ing", "ly", "er", "est")


def longest_run(a, b):
    best = 0
    for i in range(len(a)):
        for j in range(len(b)):
            k = 0
            while i + k < len(a) and j + k < len(b) and a[i + k] == b[j + k]:
                k += 1
            best = max(best, k)
    return best


def main():
    dictionary = {w.strip().lower() for w in open("/usr/share/dict/words")}
    for path in sys.argv[1:]:
        d = json.load(open(path))
        runs, glued = [], []
        for name, rows in d["runs"].items():
            earlier = []
            for r in rows:
                if r["status"] != "OK":
                    continue
                w = words(r["answer"])
                if not r["probe"] and earlier:
                    runs.append(max(longest_run(w, p) for p in earlier))
                earlier.append(w)
                for x in re.findall(r"[A-Za-z]+", r["answer"]):
                    lx = x.lower()
                    if lx in dictionary or lx in KNOWN or len(lx) < 5:
                        continue
                    if any(lx.endswith(s) and lx[: -len(s)] in dictionary for s in SUFFIXES):
                        continue
                    if any(lx[:k] in dictionary and lx[k:] in dictionary for k in range(2, len(lx) - 1)):
                        glued.append((name, r["i"], x))
        print(path, {"answers_with_copy_ge_8_words": sum(x >= 8 for x in runs),
                     "answers_with_copy_ge_12_words": sum(x >= 12 for x in runs),
                     "longest_copy_words": max(runs), "glued_words": glued})


if __name__ == "__main__":
    main()
