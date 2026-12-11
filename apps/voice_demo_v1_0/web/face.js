// Socrates' face: a 3D talking head (TalkingHead 1.8.2 + three.js 0.186.1, both MIT, served from
// ./vendor). Loaded by app.js only when the server offers a head model and the visitor has not
// turned the face off. Each sentence is played through the head's audio graph, on the page's own
// AudioContext, with Kokoro's word and mouth-shape timings, so lips and voice share one clock.
import * as THREE from "three";
import { TalkingHead } from "talkinghead";

const END_SLACK_MS = 250; // if the head's end marker does not fire (hidden tab), finish this long after the audio

export async function createFace(node, url, audioCtx, onProgress) {
  const head = new TalkingHead(node, {
    audioCtx, // the page's context: one user click unlocks sound for both paths
    lipsyncModules: ["en"], // used only when a sentence arrives without timings
    lipsyncLang: "en",
    cameraView: "head",
    ...framing(node), // set again whenever the panel changes shape (see framing below)
    cameraRotateEnable: false,
    cameraZoomEnable: false,
    cameraPanEnable: false,
    modelFPS: 30,
    modelPixelRatio: 1, // multiplied by the screen's own ratio; more only loads the GPU the model also uses
    avatarMood: "neutral",
    avatarIdleEyeContact: 0.4,
    avatarSpeakingEyeContact: 0.6,
    // Lighting (revised 2026-12-07 UTC): TalkingHead's room environment map lit the pale face evenly from
    // every side, so it looked flat; the key light was bluish. Less environment and ambient light, and a
    // warm key light from the front-left above, give the face its shape.
    lightAmbientIntensity: 0.2,
    lightDirectColor: 0xfff6ee,
    lightDirectIntensity: 7,
    lightDirectPhi: 1.0,
    lightDirectTheta: 0.7,
  });
  head.scene.environmentIntensity = 0.35;
  // TalkingHead sends speech through a "dry" ConvolverNode (a one-sample impulse). With the Web
  // Audio default normalize = true that impulse is scaled down and the voice is about 12 dB quieter
  // than on the voice-only page (measured 0.054 vs 0.212 RMS for the same tone); without
  // normalisation the impulse passes the sound unchanged.
  head.audioReverbNode.normalize = false;
  await head.setReverb(null);
  await head.showAvatar(
    {
      url,
      body: "M",
      avatarMood: "neutral",
      lipsyncLang: "en",
      // This head is an old man with heavy lids and a forward neck: raise the head a little and
      // keep the eyes open (TalkingHead's avatar baseline, as its README does for Avaturn heads).
      baseline: { headRotateX: -0.12, eyeWideLeft: 0.35, eyeWideRight: 0.35, eyesLookDown: 0 },
    },
    (event) => {
      if (onProgress && event.lengthComputable) onProgress(event.loaded / event.total);
    }
  );
  // Hair cards (beard, moustache, eyebrows, eyelashes) are alpha-clipped; with alpha to coverage the
  // renderer's multisampling softens their edges, so the beard looks less like separate strings.
  head.armature.traverse((o) => {
    if (!o.isMesh || !/beard|moustache|eyebrow|eyelash/i.test(o.name)) return;
    for (const m of Array.isArray(o.material) ? o.material : [o.material]) {
      m.alphaToCoverage = true;
      m.needsUpdate = true;
    }
  });
  addShadows(head);
  // The panel is wide and short above the conversation, nearly square beside it (wide screens): the
  // camera comes closer for a wide panel and steps back, a little lower, for a square one.
  new ResizeObserver(() => {
    if (node.clientHeight > 0) head.setView("head", framing(node));
  }).observe(node);
  return new Face(head);
}

// Shadows from the key light (2026-12-07 UTC): without them the nose, brows, lips and beard cast no shadow
// on the face, which made it look pasted together. TalkingHead turns shadows off; here the key light
// casts a soft shadow map that covers only the head and shoulders (the light keeps its direction; its
// target moves from the floor to the head so that a small, sharp map is enough). The eyes and eyelashes
// cast none: the clear cornea shell would darken the whole eye.
const SHADOW_HALF_SIZE = 0.6; // metres around the head: the head, beard and shoulders
export function addShadows(head) {
  const light = head.lightDirect;
  const centre = head.armature.getObjectByName("Head").getWorldPosition(new THREE.Vector3());
  const direction = light.position.clone().sub(light.target.position);
  light.target.position.copy(centre);
  head.scene.add(light.target);
  light.position.copy(centre).add(direction);
  light.castShadow = true;
  light.shadow.mapSize.set(1024, 1024);
  light.shadow.radius = 3;
  light.shadow.bias = -0.0005;
  light.shadow.normalBias = 0.002;
  const cam = light.shadow.camera;
  Object.assign(cam, { left: -SHADOW_HALF_SIZE, right: SHADOW_HALF_SIZE, top: SHADOW_HALF_SIZE, bottom: -SHADOW_HALF_SIZE });
  Object.assign(cam, { near: 0.1, far: direction.length() + 1 });
  cam.updateProjectionMatrix();
  head.renderer.shadowMap.enabled = true;
  head.renderer.shadowMap.type = THREE.PCFShadowMap;
  head.armature.traverse((o) => {
    if (!o.isMesh) return;
    o.castShadow = !/high-poly|eyelash/i.test(o.name);
    o.receiveShadow = true;
    for (const m of Array.isArray(o.material) ? o.material : [o.material]) m.needsUpdate = true;
  });
}

// Camera for the panel's shape: wide (2.4:1 and wider) as tuned for the panel above the conversation;
// square (1:1) so that the whole head shows with room above it; in between, a straight-line blend.
function framing(node) {
  const aspect = node.clientHeight > 0 ? node.clientWidth / node.clientHeight : 2.4;
  const t = Math.min(1, Math.max(0, (aspect - 1) / 1.4));
  return { cameraDistance: 0.2 - 0.65 * t, cameraY: 0.1 - 0.1 * t };
}

class Face {
  constructor(head) {
    this.head = head;
    this.pending = null; // resolver of the sentence being spoken
  }

  // Speak one decoded sentence. `timing` holds words/wtimes/wdurations and visemes/vtimes/vdurations
  // in milliseconds (from the server); without them, word times are spread over the audio by length.
  speak(buffer, timing, text) {
    const ms = buffer.duration * 1000;
    const item = { audio: buffer };
    if (timing && timing.words && timing.words.length) {
      Object.assign(item, {
        words: timing.words,
        wtimes: timing.wtimes,
        wdurations: timing.wdurations,
      });
      if (timing.visemes && timing.visemes.length) {
        Object.assign(item, { visemes: timing.visemes, vtimes: timing.vtimes, vdurations: timing.vdurations });
      }
    } else {
      Object.assign(item, estimateWords(text, ms));
    }
    return new Promise((resolve) => {
      let done = false;
      const finish = () => {
        if (done) return;
        done = true;
        clearTimeout(timer);
        if (this.pending === finish) this.pending = null;
        resolve();
      };
      const timer = setTimeout(finish, ms + END_SLACK_MS);
      this.pending = finish;
      item.markers = [finish];
      item.mtimes = [ms];
      // isRaw: no extra pause or pre-roll between sentences, so timing matches the voice-only page.
      this.head.speakAudio(item, { isRaw: true, lipsyncLang: "en" });
    });
  }

  // The page opened a new AudioContext (the old one was stuck): rebuild the head's audio graph on it.
  useAudio(audioCtx) {
    if (this.head.audioCtx === audioCtx) return;
    this.stop();
    this.head.opt.audioCtx = audioCtx;
    this.head.initAudioGraph();
    this.head.audioReverbNode.normalize = false; // as in createFace: full volume
    this.head.setReverb(null);
  }

  stop() {
    this.head.stopSpeaking();
    if (this.pending) this.pending();
  }

  // Hidden: stop drawing, keep the sound. TalkingHead's stop() also suspends the AudioContext, which
  // is shared with the page's own voice player: a sentence in progress froze and later resumed on top of
  // the next one (system test v1.1, N2). Clearing the running flag is what stop() does to the drawing
  // loop (animate() returns at once), without the suspend. The sentence being spoken plays to its end,
  // and speak() resolves by its timeout, since the end marker is only checked while drawing.
  setVisible(on) {
    if (on) this.head.start();
    else this.head.isRunning = false;
  }
}

// Fallback timings when the server sends none: each word gets time in proportion to its length.
function estimateWords(text, ms) {
  const words = String(text || "").split(/\s+/).filter(Boolean);
  const total = words.reduce((n, w) => n + w.length + 1, 0) || 1;
  const wtimes = [];
  const wdurations = [];
  let t = 0;
  for (const w of words) {
    const d = (ms * (w.length + 1)) / total;
    wtimes.push(t);
    wdurations.push(d * 0.9);
    t += d;
  }
  return { words, wtimes, wdurations };
}
