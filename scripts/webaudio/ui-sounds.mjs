// Live Web Audio renderer for the interface sounds in templates/ui-sounds.json.
// No dependencies. Works with AudioContext and OfflineAudioContext.
//
//   import { createUiPlayer } from "./ui-sounds.mjs";
//   const ui = createUiPlayer(spec);
//   button.addEventListener("click", () => ui.play("click"));

/** Marsaglia's 13, 17, 5 xorshift, identical to uispec.py. Range [-1, 1). */
export function xorshift32(seed, length) {
  let x = seed >>> 0 || 1;
  const out = new Float32Array(length);
  for (let i = 0; i < length; i++) {
    x ^= x << 13;
    x >>>= 0;
    x ^= x >>> 17;
    x ^= x << 5;
    x >>>= 0;
    out[i] = x / 2147483648 - 1;
  }
  return out;
}

const noiseCache = new WeakMap();

function noiseBuffer(ctx, seed, length) {
  let perContext = noiseCache.get(ctx);
  if (!perContext) noiseCache.set(ctx, (perContext = new Map()));
  const key = `${seed}:${length}`;
  let buffer = perContext.get(key);
  if (!buffer) {
    buffer = ctx.createBuffer(1, length, ctx.sampleRate);
    buffer.copyToChannel(xorshift32(seed, length), 0);
    perContext.set(key, buffer);
  }
  return buffer;
}

function sweep(param, from, to, start, glide) {
  // Set .value too. A start time such as 0.055 s is not an exact frame in floating point, and a
  // node that begins before its first automation event uses the default (440 Hz, 350 Hz, gain 1).
  param.value = from;
  param.setValueAtTime(from, start);
  // An exponential ramp cannot start or end at 0; frequencies here are positive.
  if (to !== undefined) param.exponentialRampToValueAtTime(to, start + glide);
}

function scheduleLayer(ctx, layer, release, when, destination) {
  // Put the start a hair before a whole frame. 0.14 s * 48000 is 6720.000000000001 in floating
  // point, which would otherwise begin one frame late.
  const frame = Math.round((when + layer.start) * ctx.sampleRate);
  const start = Math.max(0, (frame - 1e-6) / ctx.sampleRate);
  const length = layer.attack + layer.decay + release;
  const envelope = ctx.createGain();
  envelope.gain.value = 0;
  envelope.gain.setValueAtTime(0, start);
  envelope.gain.linearRampToValueAtTime(layer.gain, start + layer.attack);
  envelope.gain.exponentialRampToValueAtTime(layer.gain * 0.001, start + layer.attack + layer.decay);
  envelope.gain.linearRampToValueAtTime(0, start + length);
  envelope.connect(destination);

  let source;
  const nodes = [envelope];
  if (layer.type === "tone") {
    source = ctx.createOscillator();
    source.type = "sine";
    sweep(source.frequency, layer.freq, layer.freq_end, start, layer.glide);
    source.connect(envelope);
  } else {
    source = ctx.createBufferSource();
    source.buffer = noiseBuffer(ctx, layer.seed, Math.round(length * ctx.sampleRate));
    const filter = ctx.createBiquadFilter();
    filter.type = layer.filter;
    // For lowpass and highpass BiquadFilterNode reads Q in decibels; bandpass Q is linear.
    filter.Q.value = layer.q;
    sweep(filter.frequency, layer.cutoff, layer.cutoff_end, start, layer.glide);
    source.connect(filter).connect(envelope);
    nodes.push(filter);
  }
  source.start(start);
  source.stop(start + length);
  nodes.push(source);
  source.onended = () => nodes.forEach((node) => node.disconnect());
  return start + length;
}

/** Schedule one sound. Returns the context time at which it has finished. */
export function scheduleSound(ctx, spec, name, when = ctx.currentTime, destination = ctx.destination) {
  const sound = spec.sounds[name];
  if (!sound) throw new Error(`unknown sound "${name}"`);
  return Math.max(...sound.layers.map((layer) => scheduleLayer(ctx, layer, spec.release, when, destination)));
}

/** Length of one sound in seconds, for sizing an OfflineAudioContext. */
export function soundDuration(spec, name) {
  return Math.max(...spec.sounds[name].layers.map((l) => l.start + l.attack + l.decay + spec.release));
}

/**
 * A player for a page. The context is created and resumed inside the first call to play(),
 * so call play() from a click or key handler at least once before playing from anything else.
 * Calls made before the visitor's first gesture (a hover, say) are dropped and return null.
 * Otherwise they would all queue at time 0 and sound together on the first click.
 */
export function createUiPlayer(spec, { volume = 1, context } = {}) {
  let ctx = context ?? null;
  let master = null;
  let level = volume;
  let muted = false;

  function ensure() {
    if (!ctx) ctx = new AudioContext({ latencyHint: "interactive" });
    if (!master) {
      master = ctx.createGain();
      master.gain.value = muted ? 0 : level;
      master.connect(ctx.destination);
    }
    // "interrupted" is a phone call or a locked screen; both states need resume(). It rejects or
    // stays pending without a user gesture, which is not an error worth surfacing.
    if (ctx.state === "suspended" || ctx.state === "interrupted") ctx.resume?.().catch(() => {});
    return ctx;
  }

  function apply() {
    if (master) master.gain.setTargetAtTime(muted ? 0 : level, ctx.currentTime, 0.01);
  }

  return {
    play(name, delay = 0) {
      if (ctx?.state !== "running" && globalThis.navigator?.userActivation?.hasBeenActive === false) return null;
      const active = ensure();
      return scheduleSound(active, spec, name, active.currentTime + delay, master);
    },
    setVolume(value) {
      level = Math.min(1, Math.max(0, value));
      apply();
    },
    setMuted(value) {
      muted = Boolean(value);
      apply();
    },
    get context() {
      return ctx;
    },
  };
}
