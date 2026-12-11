// Browser client for the voice demo: push-to-talk in, spoken sentences out, typed fallback.
// Plain JavaScript, no dependencies. Model text is always inserted with textContent.
"use strict";

(() => {
  const $ = (id) => document.getElementById(id);
  const ui = {
    avatar: $("avatar"),
    status: $("status"),
    statusText: $("status-text"),
    transcript: $("transcript"),
    notice: $("notice"),
    mic: $("mic"),
    micLabel: $("mic-label"),
    input: $("input"),
    send: $("send"),
    stop: $("stop"),
    reset: $("reset"),
    voice: $("voice-mode"),
    speak: $("speak-aloud"),
    modes: $("modes"),
    modeNote: $("mode-note"),
    stage: $("stage"),
    face: $("face"),
    faceStatus: $("face-status"),
    faceToggle: $("face-toggle"),
    showFace: $("show-face"),
    faceNote: $("face-note"),
    textToggle: $("text-toggle"),
    showText: $("show-text"),
    hint: $("voice-hint"),
  };

  const state = {
    sessionId: null,
    busy: false, // a turn request is running
    listening: false,
    transcribing: false, // a recorded question is being turned into text
    pendingSpeech: 0, // utterances queued or playing
    turnId: 0, // sentences of older turns are ignored
    current: null, // promise of the running turn
    offline: false, // the last request could not reach the server
    micPermission: "unknown", // "granted" | "prompt" | "denied" | "unknown"
    mode: "conversation", // "conversation" | "sources" (when the server offers both)
    modes: false, // the server offers the two modes
    serverAnswers: "plain", // "modes" | "s1" | "plain"
    works: "Plato's dialogues",
    text: true, // the conversation is shown; false: the avatar alone (only while the face is on screen)
    typed: false, // the visitor has typed on this page
  };

  // ------------------------------------------------------------ status
  const LABELS = {
    loading: "Starting…",
    idle: "Ready",
    listening: "Listening…",
    thinking: "Thinking…",
    speaking: "Speaking…",
    error: "Not connected",
  };

  function setStatus(name) {
    ui.status.dataset.state = name;
    ui.avatar.dataset.state = name;
    ui.statusText.textContent = LABELS[name];
  }

  function settle() {
    if (state.listening) setStatus("listening");
    else if (state.pendingSpeech > 0) setStatus("speaking");
    else if (state.busy || state.transcribing) setStatus("thinking");
    else if (state.offline) setStatus("error");
    else setStatus("idle");
    ui.stop.disabled = !(state.busy || state.pendingSpeech > 0);
    if (state.pendingSpeech === 0) {
      for (const row of document.querySelectorAll(".msg.speaking")) row.classList.remove("speaking");
    }
  }

  /** Show a message above the controls; `content` is text or a DOM node. `kind` lets a later event clear it. */
  function notice(content, kind = "") {
    ui.notice.replaceChildren();
    if (content) {
      const close = document.createElement("button");
      close.type = "button";
      close.className = "notice-close";
      close.setAttribute("aria-label", "Dismiss this message");
      close.textContent = "×";
      close.addEventListener("click", () => notice(""));
      const body = document.createElement("div");
      body.append(content);
      ui.notice.append(close, body);
    }
    ui.notice.hidden = !content;
    ui.notice.dataset.kind = content ? kind : "";
  }

  function clearNotice(kind) {
    if (ui.notice.dataset.kind === kind) notice("");
  }

  // --------------------------------------------------------------- api
  async function post(path, body) {
    let response;
    try {
      response = await fetch(path, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body || {}),
      });
    } catch {
      state.offline = true;
      throw Object.assign(new Error("Cannot reach the avatar server. Is it still running?"), { status: 0 });
    }
    state.offline = false;
    if (!response.ok) {
      let detail = `Request failed (${response.status}).`;
      try {
        const data = await response.json();
        if (typeof data.detail === "string") detail = data.detail;
      } catch {
        /* keep the generic message */
      }
      throw Object.assign(new Error(detail), { status: response.status });
    }
    return response;
  }

  async function newSession() {
    const body = { voice: ui.voice.checked };
    if (state.modes) body.mode = state.mode;
    const response = await post("/api/sessions", body);
    state.sessionId = (await response.json()).session_id;
  }

  async function postTurn(text) {
    for (let attempt = 0; attempt < 4; attempt++) {
      if (!state.sessionId) await newSession();
      try {
        return await post(`/api/sessions/${state.sessionId}/turn`, { text });
      } catch (error) {
        if (error.status === 404) {
          state.sessionId = null;
          notice("The previous session had expired, so a new conversation was started.", "session");
        } else if (error.status === 409) {
          await new Promise((resolve) => setTimeout(resolve, 400)); // previous answer still closing
        } else if (error.status === 422) {
          throw new Error("That message is too long. Please shorten it.");
        } else {
          throw error;
        }
      }
    }
    throw new Error("The server is busy. Please try again in a moment.");
  }

  async function readEvents(response, onEvent) {
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      let newline;
      while ((newline = buffer.indexOf("\n")) >= 0) {
        const line = buffer.slice(0, newline).trim();
        buffer = buffer.slice(newline + 1);
        if (line) onEvent(JSON.parse(line));
      }
    }
    buffer += decoder.decode();
    if (buffer.trim()) onEvent(JSON.parse(buffer));
  }

  // -------------------------------------------------------- transcript
  function addMessage(role, text) {
    $("welcome")?.remove();
    const row = document.createElement("div");
    row.className = `msg ${role}`;
    const bubble = document.createElement("p");
    bubble.textContent = text;
    row.appendChild(bubble);
    ui.transcript.appendChild(row);
    row.scrollIntoView({ block: "end" });
    return bubble;
  }

  // ------------------------------------------------- answers and sources
  // The final answer: **bold** and *italic* shown as such (built with DOM nodes, never HTML);
  // the [E1] markers of a checked answer become buttons that show their passage.
  // As in Markdown, emphasis needs no space just inside its asterisks and no letter or digit just
  // outside them, so arithmetic ("2 * 3 * 4") and products ("a*b") stay as written.
  const BOLD = /(?<![\w*])\*\*(?=[^\s*])[^*\n]+?(?<=[^\s*])\*\*(?![\w*])/;
  const ITALIC = /(?<![\w*])\*(?=[^\s*])[^*\n]+?(?<=[^\s*])\*(?![\w*])/;
  const EMPHASIS = new RegExp(`(${BOLD.source}|${ITALIC.source})`);

  function appendEmphasis(parent, text) {
    for (const part of text.split(EMPHASIS)) {
      if (new RegExp(`^${BOLD.source}$`).test(part)) {
        const strong = document.createElement("strong");
        strong.textContent = part.slice(2, -2);
        parent.append(strong);
      } else if (new RegExp(`^${ITALIC.source}$`).test(part)) {
        const em = document.createElement("em");
        em.textContent = part.slice(1, -1);
        parent.append(em);
      } else if (part) {
        parent.append(part);
      }
    }
  }

  // An answer still appearing: emphasis that has begun but not ended is shown as emphasis, not as asterisks.
  function renderPartial(bubble, text) {
    const open = text.match(/(?<![\w*])(\*{1,2})(?=[^\s*])[^*\n]*$/);
    bubble.replaceChildren();
    appendEmphasis(bubble, open ? text.trimEnd() + open[1] : text);
  }

  function renderAnswer(bubble, row, text, markers) {
    bubble.replaceChildren();
    for (const part of text.split(/(\[E[1-9]\d*\])/)) {
      if (!markers || !/^\[E[1-9]\d*\]$/.test(part)) {
        appendEmphasis(bubble, part);
        continue;
      }
      const chip = document.createElement("button");
      chip.type = "button";
      chip.className = "cite";
      chip.textContent = part.slice(1, -1);
      chip.title = "Show this passage";
      chip.addEventListener("click", () => showPassage(row, part));
      bubble.append(chip);
    }
  }

  function showPassage(row, marker) {
    const line = [...row.querySelectorAll(".source-line")].find((el) => el.dataset.marker === marker);
    if (!line) return;
    const box = line.closest("details");
    if (box) box.open = true;
    line.scrollIntoView({ block: "center", behavior: "smooth" });
    line.classList.remove("flash");
    void line.offsetWidth; // restart the animation
    line.classList.add("flash");
  }

  const SPEAKER = /^([A-Z][A-Z]+(?: [A-Z]+)?):\s*/;

  function sourceLine(line) {
    const item = document.createElement("li");
    item.className = `source-line ${line.role}`;
    item.title = line.passage_id || "";
    if (line.marker) {
      item.dataset.marker = line.marker;
      const chip = document.createElement("span");
      chip.className = "marker";
      chip.textContent = line.marker.slice(1, -1);
      item.append(chip);
    }
    let text = line.text || "";
    const speaker = text.match(SPEAKER);
    if (speaker) {
      const who = document.createElement("span");
      who.className = "speaker";
      who.textContent = speaker[1].toLowerCase();
      item.append(who);
      text = text.slice(speaker[0].length);
    }
    const body = document.createElement("span");
    body.className = "line-text";
    // The passage text is exact; "…" marks where it was cut from a longer passage.
    body.textContent = (line.cut_start ? "… " : "") + text + (line.cut_end ? " …" : "");
    item.append(body);
    return item;
  }

  // Passages under a checked answer: those it cites, or, when it declines, those it found;
  // each shown in its exchange, with nearby lines as context.
  function showSources(row, done) {
    const cards = Array.isArray(done.source_cards) ? done.source_cards : [];
    if (cards.length) {
      const cited = Boolean(done.sources && done.sources.length);
      const lines = cards.flatMap((card) => card.lines || []);
      const evidence = lines.filter((line) => line.role !== "context").length;
      const box = document.createElement("details");
      box.className = cited ? "sources" : "sources declined";
      box.open = true;
      const summary = document.createElement("summary");
      summary.textContent = cited
        ? `Sources cited (${evidence} ${evidence === 1 ? "passage" : "passages"})`
        : `Passages found, not used as support (${evidence})`;
      box.append(summary);
      if (lines.some((line) => line.role === "context")) {
        const legend = document.createElement("div");
        legend.className = "sources-legend";
        legend.textContent = cited
          ? "Marked lines are cited by the answer; grey lines are the surrounding exchange, for context."
          : "Grey lines are the surrounding exchange, for context.";
        box.append(legend);
      }
      for (const card of cards) {
        const section = document.createElement("section");
        section.className = "source-card";
        const head = document.createElement("div");
        head.className = "source-work";
        head.textContent = card.work || "";
        const list = document.createElement("ol");
        for (const line of card.lines || []) list.append(sourceLine(line));
        section.append(head, list);
        box.append(section);
      }
      row.append(box);
    } else if (done.is_answer && done.grounded_mode === "inquiry") {
      addRowNote(row, "Treated as a reasoning question, so no passages were used.");
    }
  }

  function addRowNote(row, text, action) {
    const note = document.createElement("div");
    note.className = "answer-note";
    note.append(text);
    if (action) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "link";
      button.textContent = action.label;
      button.addEventListener("click", action.run);
      note.append(" ", button);
    }
    row.append(note);
  }

  // --------------------------------------------------------------- modes
  function modeNoteText() {
    if (state.serverAnswers === "s1") {
      return `Every answer comes from the research system S1: questions about Socrates, Plato or a dialogue are answered from passages of ${state.works}, shown under the answer. Answers are checked first, so they take about half a minute, and some are declined.`;
    }
    if (state.mode === "sources") {
      return `Sources: questions about Socrates, Plato or a dialogue are answered from passages of ${state.works}, shown under the answer. These answers are checked first, so they take about half a minute, and some are declined. Other questions are answered at once.`;
    }
    return "Conversation: quick answers from the model alone, not checked against Plato's text. Switch to Sources for answers about the dialogues with their passages.";
  }

  function applyMode() {
    for (const button of ui.modes.querySelectorAll("[data-mode]")) {
      button.setAttribute("aria-checked", String(button.dataset.mode === state.mode));
    }
    ui.modeNote.textContent = modeNoteText();
    ui.modeNote.hidden = state.serverAnswers === "plain";
  }

  // Returns whether the mode is now `mode`.
  async function setMode(mode) {
    if (!state.modes) return false;
    if (mode === state.mode) return true;
    const previous = state.mode;
    state.mode = mode;
    applyMode();
    if (!state.sessionId) return true; // the next session is created with this mode
    try {
      await post(`/api/sessions/${state.sessionId}/mode`, { mode });
    } catch (error) {
      if (error.status === 404) {
        state.sessionId = null; // the next session is created with this mode
      } else {
        state.mode = previous;
        applyMode();
        notice(error.message, "session");
        return false;
      }
    }
    return true;
  }

  for (const button of ui.modes.querySelectorAll("[data-mode]")) {
    button.addEventListener("click", () => setMode(button.dataset.mode));
  }

  ui.modes.addEventListener("keydown", (event) => {
    if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
    event.preventDefault();
    const next = state.mode === "conversation" ? "sources" : "conversation";
    setMode(next).then(() => ui.modes.querySelector(`[data-mode="${next}"]`).focus());
  });

  // ---------------------------------------------------- speech output
  // Two voices, chosen from /api/health at start:
  //  - "local": Socrates' voice, made on the computer running Socrates (Kokoro). Each sentence
  //    is requested as soon as it arrives and played in order, so the next one is usually
  //    ready before the current one ends. Same voice in every browser.
  //  - "browser": the browser's built-in voices (they differ between computers).
  // If the local voice fails, the page switches to the browser's voice for the rest of the visit.
  const synth = window.speechSynthesis || null;
  const AudioContextClass = window.AudioContext || window.webkitAudioContext || null;
  let speechOutput = "local";
  let chosenVoice = null;
  let primed = false;
  let audioCtx = null;
  let playing = null; // the sentence being played (local voice)
  let playChain = Promise.resolve(); // sentences play one after another
  let speechGen = 0; // stopSpeaking() starts a new generation; older sentences are dropped
  const downloads = new Set(); // AbortControllers of sentence requests in flight
  let soundBlocked = false; // the browser plays no sound: answers are text until the visitor's next click
  let clockSeen = -1; // the audio clock at the last check (soundRuns)
  let toSay = []; // the spoken parts of the latest answer, for "Turn on sound"

  // ------------------------------------------------- avatar first, text optional
  // With the face on screen the page starts as the avatar with Speak under it, and the conversation is
  // hidden. It appears when the visitor types or ticks "Show text", and whenever the voice and the face
  // are not enough: the face or the voice is off, the microphone cannot be used, a checked answer has
  // passages to read, or the system has a message (an error, the safety message with its phone numbers).
  const TEXT_PREF = "socrates.text";
  const narrow = window.matchMedia("(max-width: 600px)");

  function savedText() {
    try {
      return localStorage.getItem(TEXT_PREF);
    } catch {
      return null; // private browsing: not remembered
    }
  }

  function setText(on) {
    state.text = on;
    const avatarFirst = !on && !ui.stage.hidden;
    const changed = document.body.classList.contains("avatar-first") !== avatarFirst;
    document.body.classList.toggle("avatar-first", avatarFirst);
    ui.showText.checked = !avatarFirst;
    ui.textToggle.hidden = ui.stage.hidden;
    if (!changed) return;
    foldNotes();
    if (!avatarFirst && !$("welcome")) ui.transcript.scrollTop = ui.transcript.scrollHeight; // the latest words
  }

  // When the face appears: the visitor's own choice, else text only if it is already needed.
  function chooseText() {
    const saved = savedText();
    const needed = state.typed || !ui.speak.checked || ui.mic.disabled || state.micPermission === "denied";
    setText(saved === "off" && !state.typed && ui.speak.checked ? false : saved === "on" || needed);
  }

  // The notes are folded on a phone and under the avatar alone, and open otherwise (style.css).
  function foldNotes() {
    $("notes").open = !narrow.matches && !document.body.classList.contains("avatar-first");
  }
  narrow.addEventListener("change", foldNotes);
  foldNotes();

  ui.showText.addEventListener("change", () => {
    try {
      localStorage.setItem(TEXT_PREF, ui.showText.checked ? "on" : "off");
    } catch {
      /* private browsing: not remembered */
    }
    state.typed = false; // an explicit choice; typing again shows the text again
    setText(ui.showText.checked);
  });

  ui.input.addEventListener("input", () => {
    if (!ui.input.value) return;
    state.typed = true;
    if (!state.text) setText(true);
  });

  // ------------------------------------------------------------- face
  // Socrates' face (face.js): offered when /api/health names a head model and the voice is local.
  // Off by the visitor's choice (remembered), or when the browser cannot show it, the page plays
  // the same audio without it.
  const FACE_PREF = "socrates.face";
  let face = null; // the loaded face, or null
  let faceLoading = null; // promise while the head model loads
  let faceUrl = null;

  function faceShown() {
    return face !== null && ui.showFace.checked && !ui.stage.hidden;
  }

  function webglAvailable() {
    try {
      return !!document.createElement("canvas").getContext("webgl2");
    } catch {
      return false;
    }
  }

  function loadFace() {
    if (face || faceLoading) return faceLoading;
    ui.stage.hidden = false;
    ui.faceStatus.textContent = "Loading Socrates' face…";
    chooseText();
    if (!audioCtx) openAudio(); // shared with the face; unlocked by the first click
    faceLoading = import("./face.js")
      .then(({ createFace }) =>
        createFace(ui.face, faceUrl, audioCtx, (part) => {
          ui.faceStatus.textContent = `Loading Socrates' face… ${Math.round(part * 100)}%`;
        })
      )
      .then((loaded) => {
        face = loaded;
        face.useAudio(audioCtx); // replaced while the head was loading (renewAudio)
        ui.faceStatus.textContent = "";
        if (!ui.showFace.checked) hideFace();
      })
      .catch((error) => {
        console.warn(error);
        ui.stage.hidden = true;
        ui.faceToggle.hidden = true;
        ui.faceNote.hidden = true;
        setText(true);
        notice("Socrates' face cannot be shown in this browser; the voice works as before.", "face");
      })
      .finally(() => {
        faceLoading = null;
      });
    return faceLoading;
  }

  function hideFace() {
    ui.stage.hidden = true;
    face?.setVisible(false);
    setText(true);
  }

  function showFace() {
    if (!face) {
      loadFace();
      return;
    }
    ui.stage.hidden = false;
    face.setVisible(true);
    chooseText();
  }

  ui.showFace.addEventListener("change", () => {
    try {
      localStorage.setItem(FACE_PREF, ui.showFace.checked ? "on" : "off");
    } catch {
      /* private browsing: not remembered */
    }
    if (ui.showFace.checked) showFace();
    else hideFace();
  });

  function setUpFace(health) {
    faceUrl = typeof health?.face === "string" && health.face ? health.face : null;
    if (!faceUrl || !useLocalVoice() || !webglAvailable()) return;
    ui.faceToggle.hidden = false;
    ui.faceNote.hidden = false;
    // On by default, also on a phone: the conversation starts hidden, so the face has room there too
    // (it was off on phones before; system test v1.1, N3). A visitor's own choice is remembered and wins.
    let pref = "on";
    try {
      pref = localStorage.getItem(FACE_PREF) || pref;
    } catch {
      /* default */
    }
    ui.showFace.checked = pref !== "off";
    if (ui.showFace.checked) loadFace();
  }

  function useLocalVoice() {
    return speechOutput === "local" && AudioContextClass !== null;
  }

  function canSpeak() {
    return useLocalVoice() || synth !== null;
  }

  function pickVoice() {
    const english = synth.getVoices().filter((v) => /^en([-_]|$)/i.test(v.lang));
    chosenVoice =
      english.find((v) => v.localService && /^en[-_](GB|US)/i.test(v.lang)) ||
      english.find((v) => v.default) ||
      english[0] ||
      null;
  }

  if (synth) {
    pickVoice();
    synth.addEventListener("voiceschanged", pickVoice);
  }

  function primeSpeech() {
    // Browsers only allow sound that starts inside a user action (click, key press).
    if (useLocalVoice()) {
      if (soundBlocked) renewAudio();
      if (!audioCtx) openAudio();
      if (audioCtx.state !== "running") audioCtx.resume().catch(() => {}); // "suspended" or "interrupted"
    }
    // The browser voice is primed too, so a fallback in the middle of an answer can still speak.
    if (synth && !primed) {
      synth.speak(new SpeechSynthesisUtterance(""));
      primed = true;
    }
  }

  // ---- is there sound?
  // A browser can hold the sound back without an error: no click yet, another app or a call took the
  // sound, the computer slept. The audio clock then stands still. Until 2026-12-10 the page waited for the
  // voice in silence (9 s without voice or text, and "Speaking…"). Now it checks the clock before and during
  // each sentence; if it stands still, the answer is shown at once with a button that starts the sound.
  const SOUND_START_MS = 1500; // the longest wait for the clock to start, or to go on
  const FIRST_CHECK_MS = 2500; // when a question is sent: about the time the first words take

  // iPhone and iPad: "playback" sounds also with the silent switch on; recording needs "play-and-record".
  function soundUse(type) {
    try {
      if (navigator.audioSession) navigator.audioSession.type = type;
    } catch {
      /* not offered by this browser */
    }
  }

  function openAudio() {
    soundUse("playback");
    audioCtx = new AudioContextClass();
    clockSeen = -1;
  }

  // Inside a click: a stuck AudioContext often stays stuck, a new one starts.
  function renewAudio() {
    const old = audioCtx;
    soundBlocked = false;
    clearNotice("sound");
    openAudio();
    face?.useAudio(audioCtx);
    if (old && !faceLoading) old.close().catch(() => {}); // a head still loading holds the old one
  }

  async function soundRuns(limit = SOUND_START_MS) {
    const until = performance.now() + limit;
    const ctx = audioCtx;
    if (ctx.state !== "running") ctx.resume().catch(() => {});
    for (;;) {
      if (ctx.state === "running" && ctx.currentTime > clockSeen && ctx.currentTime > 0) {
        clockSeen = ctx.currentTime;
        return true;
      }
      if (performance.now() >= until) return false;
      await new Promise((resolve) => setTimeout(resolve, 20));
    }
  }

  function soundFailed() {
    if (soundBlocked) return;
    soundBlocked = true;
    console.warn(`No sound: the audio is ${audioCtx.state} at ${audioCtx.currentTime.toFixed(2)} s.`);
    stopSpeaking(); // shows the whole text
    setText(true);
    settle();
    const box = document.createElement("p");
    const button = document.createElement("button");
    button.type = "button";
    button.className = "notice-action";
    button.textContent = "Turn on sound";
    button.addEventListener("click", () => {
      const parts = toSay;
      primeSpeech();
      stopSpeaking();
      for (const part of parts) speak(part.text, part.turnId, part.row);
    });
    box.append("Your browser is not playing sound, so the answer is shown as text. ", button);
    notice(box, "sound");
  }

  // Text that follows the voice (captions.js). `follow` shows the words of one sentence while it plays,
  // on the audio clock, so a sound that starts late or pauses holds its text back too.
  const VOICE_LATE_MS = 4000; // the voice is not made in this time: show the text without waiting for it
  const CAPTION_TICK_MS = 40;
  let caption = null; // the caption of the answer being spoken
  let voiceLate = 0;

  function expectVoice(expected = true) {
    clearTimeout(voiceLate);
    const waiting = caption;
    voiceLate = expected && waiting?.following ? setTimeout(() => waiting.release(), VOICE_LATE_MS) : 0;
  }

  function follow(target, place, text, timing, buffer, gen) {
    const ctx = audioCtx;
    const start = ctx.currentTime;
    const ms = buffer.duration * 1000;
    let last = -1;
    let moved = performance.now();
    const tick = () => {
      if (gen !== speechGen) return clearInterval(timer); // stopped
      const now = (ctx.currentTime - start) * 1000;
      if (now === last) {
        if (performance.now() - moved > SOUND_START_MS) soundFailed(); // it stopped in mid-sentence
        return;
      }
      last = now;
      moved = performance.now();
      if (!target?.following) return;
      expectVoice();
      target.reveal(place.start + Captions.heard(text, timing, ms, now - (ctx.outputLatency || 0) * 1000));
    };
    const timer = setInterval(tick, CAPTION_TICK_MS);
    return () => {
      clearInterval(timer);
      target?.reveal(place.end);
    };
  }

  function speak(text, turnId, row) {
    if (!canSpeak() || !ui.speak.checked || soundBlocked || turnId !== state.turnId) return;
    const gen = speechGen;
    const own = caption;
    const place = own ? own.place(text) : null;
    if (state.pendingSpeech === 0) expectVoice();
    const audio = useLocalVoice() ? loadSpeech(text) : null; // starts the request now
    audio?.catch(() => {}); // handled when its turn to play comes
    state.pendingSpeech++;
    row.classList.add("speaking");
    settle();
    playChain = playChain.then(async () => {
      try {
        if (gen !== speechGen) return;
        if (audio) {
          try {
            const { buffer, timing } = await audio;
            if (gen !== speechGen) return;
            const runs = await soundRuns();
            if (gen !== speechGen) return;
            if (!runs) return soundFailed();
            const finish = follow(own, place, text, timing, buffer, gen);
            try {
              if (faceShown()) await face.speak(buffer, timing, text);
              else await playBuffer(buffer, gen);
            } finally {
              finish();
            }
            return;
          } catch (error) {
            if (gen !== speechGen) return;
            fallBackToBrowserVoice(error);
          }
        }
        if (synth) {
          own?.reveal(place.end); // the browser's voice gives no reliable word times: sentence by sentence
          expectVoice(false);
          await sayWithBrowser(text, gen);
        }
      } finally {
        if (gen === speechGen) {
          state.pendingSpeech = Math.max(0, state.pendingSpeech - 1);
          if (state.pendingSpeech > 0) expectVoice();
          else {
            expectVoice(false); // the rest of the answer is still being written, or it is complete
            if (own?.onRelease) own.release();
          }
          settle();
        }
      }
    });
  }

  // One sentence of Socrates' voice: {buffer, timing}; the timing says when each word (for the text) and
  // mouth shape (for the face) is heard.
  async function loadSpeech(text) {
    const controller = new AbortController();
    downloads.add(controller);
    try {
      const response = await fetch(`/api/sessions/${state.sessionId}/speech/timed`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text }),
        signal: controller.signal,
      });
      if (!response.ok) throw new Error(`Socrates' voice failed (${response.status}).`);
      const timing = await response.json();
      const data = base64ToArrayBuffer(timing.wav_base64);
      delete timing.wav_base64;
      if (!audioCtx) openAudio();
      return { buffer: await audioCtx.decodeAudioData(data), timing };
    } finally {
      downloads.delete(controller);
    }
  }

  function base64ToArrayBuffer(b64) {
    const bytes = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
    return bytes.buffer;
  }

  function playBuffer(buffer, gen) {
    return new Promise((resolve) => {
      if (gen !== speechGen) return resolve();
      const source = audioCtx.createBufferSource();
      source.buffer = buffer;
      source.connect(audioCtx.destination);
      source.onended = () => {
        if (playing === source) playing = null;
        resolve();
      };
      playing = source;
      source.start();
    });
  }

  function sayWithBrowser(text, gen) {
    return new Promise((resolve) => {
      if (gen !== speechGen) return resolve();
      const utterance = new SpeechSynthesisUtterance(text);
      if (chosenVoice) {
        utterance.voice = chosenVoice;
        utterance.lang = chosenVoice.lang;
      } else {
        utterance.lang = "en-US";
      }
      utterance.onend = resolve;
      utterance.onerror = resolve;
      synth.speak(utterance);
    });
  }

  function fallBackToBrowserVoice(error) {
    if (speechOutput !== "local") return;
    speechOutput = "browser";
    console.warn(error);
    notice(
      synth
        ? "Socrates' voice is not working right now, so the browser's voice reads the answers."
        : "Socrates' voice is not working right now; answers are shown as text.",
      "voice"
    );
    if (!synth) {
      ui.speak.checked = false;
      ui.speak.disabled = true;
      caption?.release();
      setText(true);
    }
  }

  function stopSpeaking() {
    speechGen++;
    playChain = Promise.resolve();
    for (const controller of downloads) controller.abort();
    downloads.clear();
    if (playing) {
      try {
        playing.stop();
      } catch {
        /* already ended */
      }
      playing = null;
    }
    if (synth) synth.cancel();
    face?.stop();
    state.pendingSpeech = 0;
    expectVoice(false);
    caption?.release(); // without the voice, the whole text
    caption = null;
  }

  // ------------------------------------------------------ interruption
  function interrupt() {
    state.turnId++; // sentences still arriving for the old answer are dropped
    if (recorder) stopRecording(recorder, false); // a recording in progress is discarded
    stopSpeaking();
    if (state.busy && state.sessionId) {
      post(`/api/sessions/${state.sessionId}/cancel`).catch(() => {});
    }
    settle();
  }

  // -------------------------------------------------------------- turns
  async function sendTurn(raw) {
    const text = (raw || "").trim();
    if (!text) return;
    clearNotice("session");
    if (state.current) {
      interrupt();
      await state.current.catch(() => {});
    }
    const run = runTurn(text);
    state.current = run;
    try {
      await run;
    } finally {
      if (state.current === run) state.current = null;
    }
  }

  async function runTurn(text) {
    const turnId = ++state.turnId;
    stopSpeaking();
    toSay = [];
    addMessage("user", text);
    const bubble = addMessage("assistant", "…");
    const row = bubble.parentElement;
    row.classList.add("pending");
    state.busy = true;
    settle();
    let done = null;
    ui.hint.textContent = "";
    // Read aloud: the words appear as they are heard. Otherwise: as they are written.
    const words = new Captions.Caption((text) => {
      const end = ui.transcript.scrollHeight - ui.transcript.scrollTop - ui.transcript.clientHeight < 80;
      renderPartial(bubble, text.trimStart());
      if (end) ui.transcript.scrollTop = ui.transcript.scrollHeight;
    });
    if (canSpeak() && ui.speak.checked && !soundBlocked) caption = words;
    else words.release();
    if (words === caption && useLocalVoice() && audioCtx) {
      // Checked while the answer is being written, so without sound the text does not wait for the voice.
      soundRuns(FIRST_CHECK_MS).then((runs) => {
        if (!runs && words === caption) soundFailed();
      });
    }
    try {
      const response = await postTurn(text);
      await readEvents(response, (event) => {
        if (event.type === "status") {
          // "source": a source question in Sources mode; "grounded": any turn of the S1 research mode.
          if (event.status !== "waiting") setText(true); // a checked answer: its passages are to be read
          bubble.textContent = ui.hint.textContent =
            event.status === "waiting"
              ? "Socrates is answering another visitor. Yours comes next or soon after…"
              : event.status === "source"
              ? "Searching Plato's dialogues and checking the answer… (about half a minute)"
              : "Checking the answer… (this can take about half a minute)";
        } else if (event.type === "text") {
          ui.hint.textContent = "";
          words.add(event.text);
          if (words === caption && !voiceLate && state.pendingSpeech === 0) expectVoice();
        } else if (event.type === "sentence") {
          toSay.push({ text: event.text, turnId, row });
          speak(event.text, turnId, row);
        } else if (event.type === "done") {
          done = event;
        }
      });
      if (!done) throw new Error("The connection closed before the answer was complete. Please ask again.");
      const complete = () => {
        if (done.is_answer && done.answer) renderAnswer(bubble, row, done.answer, Boolean(done.grounded));
        else bubble.textContent = done.answer || (done.status === "CANCELLED" ? "(stopped)" : "");
      };
      // An answer being read aloud is completed when the voice ends or is stopped. Checked answers (to read
      // with their passages) and messages of the system, such as the safety message, are shown at once.
      if (words.following && state.pendingSpeech > 0 && done.is_answer && !done.grounded) words.onRelease = complete;
      else {
        words.onRelease = null;
        words.release();
        complete();
      }
      if (!done.is_answer) row.classList.add("info");
      if (done.grounded || (!done.is_answer && done.status !== "CANCELLED")) setText(true);
      if (done.grounded) showSources(row, done);
      if (done.note) {
        const offer = state.modes && state.mode === "conversation" && done.route === "source";
        const again = async () => {
          if (await setMode("sources")) sendTurn(text); // never re-asked in the wrong mode
        };
        addRowNote(row, done.note, offer ? { label: "Ask again with sources", run: again } : null);
      }
      row.scrollIntoView({ block: "end" });
    } catch (error) {
      words.release();
      setText(true);
      bubble.textContent = error.message || "Something went wrong. Please ask again.";
      row.classList.add("error");
    } finally {
      row.classList.remove("pending");
      state.busy = false;
      settle();
    }
  }

  // ------------------------------------------------------ speech input
  // Two ways to hear the user, chosen from /api/health at start:
  //  - "local": the page records the microphone and the server transcribes it (Whisper,
  //    on the computer running Socrates). Works in every modern browser.
  //  - "browser": the browser's own recognition (Chrome, Edge, Safari; uses their cloud service).
  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  const IS_SAFARI = /^((?!chrome|chromium|crios|edg|android).)*safari/i.test(navigator.userAgent);
  let speechInput = "local";
  let recognition = null; // browser recognition while listening
  let recorder = null; // local recording while listening
  let heard = "";
  let liveRow = null;

  function micUnavailableReason() {
    if (!window.isSecureContext) {
      return "Voice input needs a secure link (https) or this computer's own address. You can type instead.";
    }
    if (speechInput === "local") {
      if (!navigator.mediaDevices?.getUserMedia || !window.AudioWorkletNode || !window.OfflineAudioContext) {
        return "This browser cannot record audio, so voice input is off. Use a current Chrome, Edge, Firefox or Safari; here you can type.";
      }
    } else if (!Recognition) {
      return "This browser has no speech recognition, so voice input is off. Use Chrome, Edge or Safari to talk; here you can type.";
    }
    return "";
  }

  function setMicLook(look) {
    // look: "ready" | "listening" | "blocked"
    ui.mic.classList.toggle("listening", look === "listening");
    ui.mic.classList.toggle("blocked", look === "blocked");
    ui.mic.setAttribute("aria-pressed", String(look === "listening"));
    ui.micLabel.textContent = { ready: "Speak", listening: "Send", blocked: "Mic blocked" }[look];
    ui.mic.title = {
      ready: "Press and ask your question",
      listening: "Press to finish (or just pause)",
      blocked: "The microphone is blocked. Press for how to allow it.",
    }[look];
    if (look !== "listening") ui.mic.style.removeProperty("--level");
  }

  function micHelp() {
    const box = document.createDocumentFragment();
    const intro = document.createElement("p");
    intro.textContent = "The microphone is blocked for this page. To allow it:";
    const steps = document.createElement("ol");
    const items = IS_SAFARI
      ? ["In the menu bar, choose Safari › Settings for This Website…", "Set Microphone to Allow.", "Reload this page."]
      : ["Click the icon at the left of the address bar.", "Set Microphone to Allow.", "Reload this page."];
    for (const text of items) {
      const li = document.createElement("li");
      li.textContent = text;
      steps.append(li);
    }
    const system = document.createElement("p");
    system.textContent =
      "Still blocked? Open System Settings › Privacy & Security › Microphone and switch your browser on. You can always type instead.";
    box.append(intro, steps, system);
    return box;
  }

  function applyPermission(permission) {
    state.micPermission = permission;
    if (permission === "denied" && savedText() !== "off") setText(true); // the visitor has to type
    if (state.listening) return;
    setMicLook(permission === "denied" ? "blocked" : "ready");
    if (permission !== "denied") clearNotice("mic");
  }

  async function watchPermission() {
    try {
      const status = await navigator.permissions.query({ name: "microphone" });
      applyPermission(status.state);
      status.onchange = () => applyPermission(status.state);
    } catch {
      /* Permission queries for the microphone are not supported here; we learn on first use. */
    }
  }

  /** Open the microphone (the browser asks on first use); null with a notice when it cannot be used. */
  async function openMicrophone(constraints) {
    soundUse("play-and-record");
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: constraints });
      applyPermission("granted");
      return stream;
    } catch (error) {
      soundUse("playback");
      if (error.name === "NotAllowedError" || error.name === "SecurityError") {
        applyPermission("denied");
        notice(micHelp(), "mic");
      } else if (error.name === "NotFoundError" || error.name === "OverconstrainedError") {
        notice("No microphone was found. Connect one, or type your question.", "mic");
      } else if (error.name === "NotReadableError") {
        notice(
          "The microphone is busy or blocked by macOS. Close other apps that use it, or check System Settings › Privacy & Security › Microphone.",
          "mic",
        );
      } else {
        notice(`The microphone could not be used (${error.name}). You can type your question.`, "mic");
      }
      return null;
    }
  }

  function setListening(on) {
    state.listening = on;
    setMicLook(on ? "listening" : state.micPermission === "denied" ? "blocked" : "ready");
    settle();
  }

  function showLiveRow(text) {
    if (!liveRow) {
      liveRow = addMessage("user", text).parentElement;
      liveRow.classList.add("live");
    } else {
      liveRow.firstChild.textContent = text;
    }
  }

  function endLiveRow() {
    liveRow?.remove();
    liveRow = null;
  }

  // ---- local: record here, transcribe on the server
  const SAMPLE_RATE = 16000; // what the server expects
  const MAX_SECONDS = 29.5; // the server accepts 30 s (Whisper's window)
  const END_SILENCE_MS = 1300; // a pause this long after speech ends the question
  const NO_SPEECH_MS = 8000; // stop waiting when nothing is said
  const MIN_SPEECH_LEVEL = 0.015; // RMS; the noise floor raises it in noisy rooms

  async function startRecording() {
    const stream = await openMicrophone({
      channelCount: 1,
      echoCancellation: true,
      noiseSuppression: true,
      autoGainControl: true,
    });
    if (!stream) return;
    const rec = {
      stream,
      context: new AudioContext(),
      chunks: [],
      samples: 0,
      started: performance.now(),
      lastSpeech: 0, // time of the last loud batch; 0 until speech starts
      floor: 0.005, // running estimate of the background level
      done: false,
    };
    recorder = rec;
    setListening(true);
    showLiveRow("Listening…");
    try {
      await rec.context.audioWorklet.addModule("recorder-worklet.js");
      if (rec.done) return; // cancelled while loading
      const source = rec.context.createMediaStreamSource(stream);
      const node = new AudioWorkletNode(rec.context, "recorder", { numberOfInputs: 1, numberOfOutputs: 0 });
      node.port.onmessage = (event) => onAudio(rec, event.data);
      source.connect(node);
      if (rec.context.state === "suspended") await rec.context.resume();
    } catch {
      stopRecording(rec, false);
      notice("Recording could not start in this browser. Please type your question.", "mic");
    }
  }

  function onAudio(rec, batch) {
    if (rec.done) return;
    rec.chunks.push(batch);
    rec.samples += batch.length;
    let sum = 0;
    for (let i = 0; i < batch.length; i++) sum += batch[i] * batch[i];
    const rms = Math.sqrt(sum / batch.length);
    // The floor follows quiet stretches quickly and loud ones slowly, so speech does not raise it.
    rec.floor = rms < rec.floor ? rms : rec.floor + (rms - rec.floor) * 0.002;
    const now = performance.now();
    if (rms > Math.max(MIN_SPEECH_LEVEL, rec.floor * 3)) rec.lastSpeech = now;
    ui.mic.style.setProperty("--level", Math.min(1, rms * 8).toFixed(2));
    const seconds = rec.samples / rec.context.sampleRate;
    if (seconds >= MAX_SECONDS) stopRecording(rec, true);
    else if (rec.lastSpeech && now - rec.lastSpeech > END_SILENCE_MS) stopRecording(rec, true);
    else if (!rec.lastSpeech && now - rec.started > NO_SPEECH_MS) stopRecording(rec, true);
  }

  /** End a recording; with `send`, transcribe it and ask the question. */
  async function stopRecording(rec, send) {
    if (rec.done) return;
    rec.done = true;
    for (const track of rec.stream.getTracks()) track.stop();
    soundUse("playback");
    const rate = rec.context.sampleRate;
    rec.context.close().catch(() => {});
    if (recorder === rec) recorder = null;
    setListening(false);
    if (!send) return endLiveRow();
    if (!rec.lastSpeech) {
      endLiveRow();
      return notice("I did not hear anything. Press Speak and try again.", "mic");
    }
    const turnId = state.turnId; // a later interruption makes this result stale
    showLiveRow("Transcribing…");
    state.transcribing = true;
    settle();
    try {
      const wav = encodeWav(await resample(join(rec.chunks, rec.samples), rate));
      const text = await transcribe(wav);
      if (turnId !== state.turnId || recorder) return; // interrupted, or a new recording started
      endLiveRow();
      if (text) sendTurn(text);
      else notice("I did not catch that. Please try again, a little closer to the microphone, or type.", "mic");
    } catch (error) {
      if (turnId === state.turnId && !recorder) {
        endLiveRow();
        notice(error.message || "Voice input failed. Please try again or type.", "mic");
      }
    } finally {
      state.transcribing = false;
      settle();
    }
  }

  function join(chunks, total) {
    const out = new Float32Array(total);
    let offset = 0;
    for (const chunk of chunks) {
      out.set(chunk, offset);
      offset += chunk.length;
    }
    return out;
  }

  /** Resample to 16 kHz with the browser's own (band-limited) resampler. */
  async function resample(samples, rate) {
    if (rate === SAMPLE_RATE) return samples;
    const length = Math.max(1, Math.round((samples.length * SAMPLE_RATE) / rate));
    const offline = new OfflineAudioContext(1, length, SAMPLE_RATE);
    const buffer = offline.createBuffer(1, samples.length, rate);
    buffer.copyToChannel(samples, 0);
    const source = offline.createBufferSource();
    source.buffer = buffer;
    source.connect(offline.destination);
    source.start();
    return (await offline.startRendering()).getChannelData(0);
  }

  /** A mono 16-bit PCM WAV file. */
  function encodeWav(samples) {
    const view = new DataView(new ArrayBuffer(44 + samples.length * 2));
    const text = (offset, s) => {
      for (let i = 0; i < s.length; i++) view.setUint8(offset + i, s.charCodeAt(i));
    };
    text(0, "RIFF");
    view.setUint32(4, 36 + samples.length * 2, true);
    text(8, "WAVE");
    text(12, "fmt ");
    view.setUint32(16, 16, true); // format chunk size
    view.setUint16(20, 1, true); // PCM
    view.setUint16(22, 1, true); // mono
    view.setUint32(24, SAMPLE_RATE, true);
    view.setUint32(28, SAMPLE_RATE * 2, true); // bytes per second
    view.setUint16(32, 2, true); // bytes per sample
    view.setUint16(34, 16, true); // bits per sample
    text(36, "data");
    view.setUint32(40, samples.length * 2, true);
    for (let i = 0; i < samples.length; i++) {
      const s = Math.max(-1, Math.min(1, samples[i]));
      view.setInt16(44 + i * 2, s < 0 ? s * 0x8000 : s * 0x7fff, true);
    }
    return new Blob([view.buffer], { type: "audio/wav" });
  }

  async function transcribe(wav) {
    let response;
    try {
      response = await fetch("/api/transcribe", { method: "POST", headers: { "Content-Type": "audio/wav" }, body: wav });
    } catch {
      state.offline = true;
      throw new Error("Cannot reach the avatar server. Is it still running?");
    }
    state.offline = false;
    let data = {};
    try {
      data = await response.json();
    } catch {
      /* handled below */
    }
    if (!response.ok) {
      throw new Error(typeof data.detail === "string" ? data.detail : `Voice input failed (${response.status}).`);
    }
    return (data.text || "").trim();
  }

  // ---- browser: the browser's own recognition
  async function startRecognition() {
    if (state.micPermission !== "granted" && navigator.mediaDevices?.getUserMedia) {
      const stream = await openMicrophone(true);
      if (!stream) return;
      for (const track of stream.getTracks()) track.stop();
    }
    heard = "";
    clearNotice("mic");
    recognition = new Recognition();
    recognition.lang = "en-US";
    recognition.interimResults = true;
    recognition.continuous = false;
    recognition.maxAlternatives = 1;
    recognition.onresult = (event) => {
      let text = "";
      for (let i = 0; i < event.results.length; i++) text += event.results[i][0].transcript;
      heard = text.trim();
      if (liveRow) liveRow.firstChild.textContent = heard || "Listening…";
    };
    recognition.onerror = (event) => {
      if (event.error === "not-allowed") {
        applyPermission("denied");
        notice(micHelp(), "mic");
      } else if (event.error === "service-not-allowed") {
        notice(
          "The browser's speech service is not available. In Safari, check that Dictation is on (System Settings › Keyboard), or use Chrome. You can always type.",
          "mic",
        );
      } else if (event.error === "no-speech") {
        notice("I did not hear anything. Press Speak and try again.", "mic");
      } else if (event.error === "audio-capture") {
        notice("No microphone was found. Connect one, or type your question.", "mic");
      } else if (event.error === "network") {
        notice(
          "This browser could not reach its speech service (some browsers, such as Brave or Arc, do not offer it, and some networks block it). Try Chrome, or type instead.",
          "mic",
        );
      } else if (event.error !== "aborted") {
        notice(`Voice input stopped (${event.error}). Press Speak to try again.`, "mic");
      }
    };
    recognition.onend = () => {
      recognition = null;
      soundUse("playback");
      endLiveRow();
      setListening(false);
      const text = heard;
      heard = "";
      if (text) sendTurn(text);
    };
    showLiveRow("Listening…");
    setListening(true);
    try {
      recognition.start();
    } catch {
      recognition = null;
      endLiveRow();
      setListening(false);
      notice("Microphone ready. Press Speak again to ask your question.", "mic");
    }
  }

  async function startListening() {
    interrupt(); // barge-in: stop speech and the running answer
    clearNotice("mic");
    if (speechInput === "local") await startRecording();
    else await startRecognition();
  }

  // ------------------------------------------------------------ wiring
  ui.mic.addEventListener("click", () => {
    primeSpeech();
    if (recorder) stopRecording(recorder, true); // finish: transcribe and send
    else if (recognition) recognition.stop(); // finish: onend sends what was heard
    else startListening(); // also when blocked: the browser re-checks, and help is shown if still blocked
  });

  ui.send.addEventListener("click", () => {
    primeSpeech();
    const text = ui.input.value;
    ui.input.value = "";
    sendTurn(text);
  });

  ui.input.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.isComposing) {
      event.preventDefault();
      ui.send.click();
    }
  });

  for (const example of document.querySelectorAll(".example")) {
    example.addEventListener("click", () => {
      primeSpeech();
      sendTurn(example.textContent);
    });
  }

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") interrupt();
  });

  ui.stop.addEventListener("click", interrupt);

  ui.reset.addEventListener("click", async () => {
    interrupt();
    if (state.current) await state.current.catch(() => {});
    try {
      if (state.sessionId) await post(`/api/sessions/${state.sessionId}/reset`);
    } catch (error) {
      if (error.status === 404) state.sessionId = null;
      else return notice(error.message, "session");
    }
    ui.transcript.replaceChildren();
    addMessage("assistant", "New conversation. What would you like to examine?").parentElement.classList.add("info");
    clearNotice("session");
    ui.hint.textContent = "New conversation. Press Speak and ask a question.";
    state.typed = false;
    if (!ui.stage.hidden) chooseText(); // as on a first visit
  });

  ui.voice.addEventListener("change", async () => {
    if (!state.sessionId) return; // the next session is created with the current setting
    try {
      await post(`/api/sessions/${state.sessionId}/voice`, { on: ui.voice.checked });
    } catch (error) {
      if (error.status === 404) state.sessionId = null;
      else notice(error.message, "session");
    }
  });

  ui.speak.addEventListener("change", () => {
    if (!ui.speak.checked) {
      stopSpeaking();
      setText(true); // nothing is heard: show it
    }
    settle();
  });

  // -------------------------------------------------------------- start
  async function start() {
    setStatus("loading");
    let health = null;
    try {
      const response = await fetch("/api/health");
      if (response.ok) health = await response.json();
    } catch {
      /* reported below */
    }
    speechInput = health?.speech_input === "browser" ? "browser" : "local";
    $("voice-note").textContent =
      speechInput === "local"
        ? "Your voice is turned into text there; the recordings themselves are not kept."
        : "Voice input uses your browser's speech service.";
    if (health?.public) {
      const relay = location.hostname.endsWith(".ts.net") ? "Tailscale" : "Cloudflare";
      $("log-note").textContent = `This link carries your messages and voice through ${relay} to the computer running Socrates. ${
        health.conversations_saved
          ? "The text of each conversation is saved there for this project."
          : "The text of conversations is not saved."
      }`;
    }
    const reason = micUnavailableReason();
    if (reason) {
      ui.mic.disabled = true;
      ui.micLabel.textContent = "No voice input";
      ui.mic.title = reason;
      notice(reason, "mic-unavailable");
    } else {
      setMicLook("ready");
      watchPermission();
    }
    speechOutput = health?.speech_output === "local" ? "local" : "browser";
    setUpFace(health);
    // Answer modes: Conversation and Sources when the server offers both (Plato's texts loaded).
    state.serverAnswers = ["modes", "s1"].includes(health?.answers) ? health.answers : "plain";
    state.modes = state.serverAnswers === "modes";
    const works = Array.isArray(health?.source_works) ? health.source_works : [];
    if (works.length > 1) state.works = `${works.slice(0, -1).join(", ")} and ${works.at(-1)}`;
    ui.modes.hidden = !state.modes;
    $("welcome-modes").hidden = !state.modes;
    for (const example of document.querySelectorAll(".source-example")) example.hidden = state.serverAnswers === "plain";
    applyMode();
    if (!canSpeak()) {
      ui.speak.checked = false;
      ui.speak.disabled = true;
    }
    try {
      if (!health) throw new Error("no server");
      await newSession();
      settle();
    } catch (error) {
      state.offline = true;
      setStatus("error");
      // A server that answered (for example "too many conversations") explains itself.
      notice(error.status ? error.message : "Cannot reach the avatar server. Start it and reload this page.", "session");
    }
  }

  start();
})();
