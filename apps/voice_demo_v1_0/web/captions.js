// The answer's text follows Socrates' voice: each word is shown when it is heard.
//
// The model writes several times faster than anyone speaks, so text shown as it arrives runs
// ahead of the voice. A Caption holds the text back and shows it up to the word being spoken.
//
// The spoken sentences have no Markdown and their dashes are commas, so positions are counted in
// letters and digits only, which the two versions share. A sentence is found again in the text by
// its letters; where the voice says something else ("2 * 2" is read "2 times 2") the position is
// approximate and the next sentence that is found corrects it.
//
// Plain script (no imports, no page access), so tests/test_captions.py can run it.
(() => {
  "use strict";

  const LETTER = /[\p{L}\p{N}]/u;
  const letters = (text) => Array.from(text).filter((c) => LETTER.test(c)).join("");

  class Caption {
    /** `show(text)` is called with the part of the text to display, each time it grows. */
    constructor(show) {
      this.show = show;
      this.text = ""; // everything received
      this.shown = 0; // characters on display
      this.following = true; // false: everything is shown as it arrives
      this.onRelease = null;
      this.letters = "";
      this.ends = []; // for each letter, its end in `text`
      this.placed = 0; // letters given to sentences so far
    }

    add(fragment) {
      let at = this.text.length;
      this.text += fragment;
      for (const c of fragment) {
        at += c.length;
        if (!LETTER.test(c)) continue;
        this.letters += c;
        for (let i = 0; i < c.length; i++) this.ends.push(at); // indexes match `letters`, also outside the BMP
      }
      if (!this.following) this.showTo(this.text.length);
    }

    /** The place of the next spoken sentence: {start, end} in letters. */
    place(sentence) {
      const wanted = letters(sentence);
      const found = wanted ? this.letters.indexOf(wanted, this.placed) : -1;
      const start = found >= 0 ? found : this.placed;
      const end = Math.min(start + wanted.length, this.letters.length);
      this.placed = end;
      return { start, end };
    }

    /** Show the text up to the end of the word that holds letter number `count`, with its punctuation. */
    reveal(count) {
      if (!this.following || count <= 0 || !this.ends.length) return;
      let to = this.ends[Math.min(count, this.ends.length) - 1];
      while (to < this.text.length && /[\p{L}\p{N}'’]/u.test(this.text[to])) to++;
      while (to < this.text.length && /[^\p{L}\p{N}\s]/u.test(this.text[to])) to++;
      this.showTo(to);
    }

    showTo(to) {
      if (to <= this.shown) return;
      this.shown = to;
      this.show(this.text.slice(0, to));
    }

    /** Stop following the voice (it ended, was stopped, or does not come): show everything. */
    release() {
      if (!this.following) return;
      this.following = false;
      this.showTo(this.text.length);
      const then = this.onRelease;
      this.onRelease = null;
      if (then) then();
    }
  }

  /**
   * How many letters of a sentence have begun to be heard after `ms`. `timing` has the voice's own word
   * times in milliseconds; without them the letters are spread over the sound.
   */
  function heard(sentence, timing, durationMs, ms) {
    const total = letters(sentence).length;
    if (ms >= durationMs) return total;
    if (ms < 0) return 0;
    if (!timing?.words?.length) return Math.min(total, Math.ceil((total * ms) / durationMs));
    let count = 0;
    for (let i = 0; i < timing.words.length && timing.wtimes[i] <= ms; i++) count += letters(timing.words[i]).length;
    return Math.min(total, count);
  }

  globalThis.Captions = { Caption, heard, letters };
})();
