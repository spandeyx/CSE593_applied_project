// In-page harness for the long-conversation study (2026-12-06). Pasted into the demo page (Chromium,
// the app's browser pane) with the face on, after one real click on the page so that audio may play.
// It types each scripted turn, presses Send, waits until the page is idle again (all sentences heard),
// and records per turn: when each sentence's audio started and ended, gaps and overlaps between
// sentences, face frames drawn (WebGL clears), page frames (requestAnimationFrame), long tasks
// (> 50 ms) and the JavaScript heap. Server-side numbers (input tokens, dropped history pairs, time to
// first text) come from the server's own session log.
(() => {
  if (window.__E) return "already installed";
  const E = (window.__E = { audio: [], runs: {}, long: [], gl: 0, raf: 0, progress: "" });

  const AS = AudioBufferSourceNode.prototype;
  const start = AS.start;
  AS.start = function (...args) {
    const ctx = this.context;
    const when = args[0] || 0;
    const delay = when > ctx.currentTime ? (when - ctx.currentTime) * 1000 : 0;
    const rec = { t0: performance.now() + delay, dur: this.buffer ? this.buffer.duration : 0, t1: null };
    E.audio.push(rec);
    this.addEventListener("ended", () => (rec.t1 = performance.now()));
    return start.apply(this, args);
  };

  const clear = WebGL2RenderingContext.prototype.clear;
  WebGL2RenderingContext.prototype.clear = function (mask) {
    if (mask & this.COLOR_BUFFER_BIT) E.gl++;
    return clear.call(this, mask);
  };

  const tick = () => {
    E.raf++;
    requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
  new PerformanceObserver((list) => {
    for (const e of list.getEntries()) E.long.push([e.startTime, e.duration]);
  }).observe({ entryTypes: ["longtask"] });

  const $ = (id) => document.getElementById(id);
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const idle = () => $("status").dataset.state === "idle";
  async function waitIdle(limitMs = 180000) {
    const t = performance.now();
    let stable = 0;
    while (stable < 3) {
      await sleep(500);
      stable = idle() ? stable + 1 : 0;
      if (performance.now() - t > limitMs) return false;
    }
    return true;
  }

  E.run = async (name, turns, pauseMs = 2000) => {
    const R = (E.runs[name] = { name, started: new Date().toISOString(), turns: [], done: false });
    for (let i = 0; i < turns.length; i++) {
      const probe = turns[i].startsWith("PROBE: ");
      const text = probe ? turns[i].slice(7) : turns[i];
      await waitIdle();
      await sleep(pauseMs);
      const a0 = E.audio.length, gl0 = E.gl, raf0 = E.raf, l0 = E.long.length;
      const rows0 = document.querySelectorAll(".transcript .assistant, .transcript [class*=assistant]").length;
      const tSend = performance.now();
      $("input").value = text;
      $("input").dispatchEvent(new Event("input", { bubbles: true }));
      $("send").click();
      await sleep(800);
      const finished = await waitIdle();
      const tIdle = performance.now() - 1500; // waitIdle needs 1.5 s of idle
      const sentences = E.audio.slice(a0).filter((a) => a.dur > 0.2);
      const gaps = [];
      for (let k = 1; k < sentences.length; k++) {
        if (sentences[k - 1].t1 !== null) gaps.push(Math.round(sentences[k].t0 - sentences[k - 1].t1));
      }
      const end = sentences.length && sentences[sentences.length - 1].t1 ? sentences[sentences.length - 1].t1 : tIdle;
      const secs = (end - tSend) / 1000;
      const longs = E.long.slice(l0);
      const bubbles = document.querySelectorAll(".transcript .message.assistant, .transcript .msg.assistant, .transcript .row.assistant");
      const last = bubbles.length ? bubbles[bubbles.length - 1].innerText : "";
      R.turns.push({
        i: i + 1,
        probe,
        user: text,
        finished,
        first_audio_s: sentences.length ? +((sentences[0].t0 - tSend) / 1000).toFixed(2) : null,
        sentences: sentences.length,
        audio_s: +sentences.reduce((n, a) => n + a.dur, 0).toFixed(2),
        turn_s: +secs.toFixed(2),
        gaps_ms: gaps,
        overlaps: gaps.filter((g) => g < -50).length,
        face_fps: +((E.gl - gl0) / secs).toFixed(1),
        page_fps: +((E.raf - raf0) / secs).toFixed(1),
        long_tasks: longs.length,
        long_ms: Math.round(longs.reduce((n, l) => n + l[1], 0)),
        heap_mb: performance.memory ? +(performance.memory.usedJSHeapSize / 1048576).toFixed(1) : null,
        status_after: $("status").dataset.state,
        answer: last.slice(0, 1200),
        rows: rows0,
      });
      E.progress = `${name} ${i + 1}/${turns.length}`;
    }
    R.done = true;
    R.ended = new Date().toISOString();
    return R;
  };
  return "installed";
})();
