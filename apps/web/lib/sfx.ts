"use client";
// Manga sound effects, synthesized with Web Audio: no files, nothing to license. Off unless the user turns it on.
import { useSyncExternalStore } from "react";

export type Sfx = "don" | "no" | "swoosh" | "stamp";
const KEY = "grandline.sound";
const subs = new Set<() => void>();
let ctx: AudioContext | null = null;

export const soundOn = () => typeof window !== "undefined" && localStorage.getItem(KEY) === "on";
// Background music: one looped track, only while sound is on and the tab is visible.
let music: HTMLAudioElement | null = null;
function syncMusic() {
  if (typeof window === "undefined") return;
  if (!soundOn() || document.hidden) return void music?.pause();
  if (!music) { music = new Audio("/music.mp3"); music.loop = true; music.volume = 0.18; }
  // Autoplay can be blocked on reload; retry on the first click or key.
  music.play().catch(() => addEventListener("pointerdown", syncMusic, { once: true }));
}
if (typeof window !== "undefined") {
  document.addEventListener("visibilitychange", syncMusic);
  syncMusic();
}

export function setSound(on: boolean) {
  localStorage.setItem(KEY, on ? "on" : "off");
  if (on) play("stamp");
  syncMusic();
  subs.forEach((f) => f());
}
export function useSound() {
  return useSyncExternalStore((f) => (subs.add(f), () => subs.delete(f)), soundOn, () => false);
}

export function play(kind: Sfx) {
  if (!soundOn()) return;
  ctx ??= new AudioContext();
  const t = ctx.currentTime, out = ctx.createGain();
  out.connect(ctx.destination);
  const tone = (type: OscillatorType, f0: number, f1: number, dur: number, vol: number, at = 0) => {
    const o = ctx!.createOscillator(), g = ctx!.createGain();
    o.type = type; o.frequency.setValueAtTime(f0, t + at); o.frequency.exponentialRampToValueAtTime(f1, t + at + dur);
    g.gain.setValueAtTime(vol, t + at); g.gain.exponentialRampToValueAtTime(0.001, t + at + dur);
    o.connect(g).connect(out); o.start(t + at); o.stop(t + at + dur);
  };
  const noise = (dur: number, vol: number, hp: number) => {
    const b = ctx!.createBuffer(1, Math.ceil(ctx!.sampleRate * dur), ctx!.sampleRate), d = b.getChannelData(0);
    for (let i = 0; i < d.length; i++) d[i] = (Math.random() * 2 - 1) * (1 - i / d.length);
    const s = ctx!.createBufferSource(), f = ctx!.createBiquadFilter(), g = ctx!.createGain();
    f.type = "highpass"; f.frequency.value = hp; g.gain.value = vol; s.buffer = b;
    s.connect(f).connect(g).connect(out); s.start(t);
  };
  if (kind === "don") { tone("sine", 160, 45, 0.45, 0.9); noise(0.08, 0.4, 800); tone("triangle", 880, 1320, 0.25, 0.15, 0.05); }
  if (kind === "no") { tone("sawtooth", 220, 110, 0.35, 0.25); tone("square", 233, 116, 0.35, 0.12); }
  if (kind === "swoosh") noise(0.3, 0.35, 2500);
  if (kind === "stamp") { tone("sine", 120, 50, 0.2, 0.8); noise(0.05, 0.5, 400); }
}
