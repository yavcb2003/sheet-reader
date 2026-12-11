import { instrument as loadInstrument, type Player } from "soundfont-player";
import type { NoteEvent } from "./types";

export type PlayRequest = {
  events: NoteEvent[];
  fromSec: number;
  untilSec: number;
  loop: boolean;
  onFrame: (sec: number) => void;
  onEnd: () => void;
};

export class Performance {
  private ac: AudioContext | null = null;
  private piano: Player | null = null;
  private loading: Promise<void> | null = null;
  private nodes: Player[] = [];
  private frame = 0;
  private generation = 0;
  running = false;

  async ensure(): Promise<void> {
    if (this.piano) return;
    this.loading ??= this.load();
    await this.loading;
  }

  private async load(): Promise<void> {
    this.ac = new AudioContext();
    this.piano = await loadInstrument(this.ac, "acoustic_grand_piano", {
      soundfont: "MusyngKite",
    });
  }

  async play(request: PlayRequest): Promise<void> {
    await this.ensure();
    this.halt();
    const generation = ++this.generation;
    const ac = this.ac;
    const piano = this.piano;
    if (!ac || !piano) return;
    if (ac.state === "suspended") await ac.resume();
    const startAt = ac.currentTime + 0.08;
    const from = request.fromSec;
    const until = Math.max(from + 0.05, request.untilSec);
    for (const event of request.events) {
      const eventEnd = event.startSec + event.durationSec;
      if (eventEnd <= from + 0.01 || event.startSec >= until) continue;
      const when = startAt + Math.max(0, event.startSec - from);
      const duration = Math.min(event.durationSec, until - Math.max(event.startSec, from));
      if (duration <= 0.02) continue;
      const node = piano.play(midiName(event.midi), when, { duration, gain: 0.65 });
      this.nodes.push(node);
    }
    this.running = true;
    const tick = () => {
      if (generation !== this.generation) return;
      const sec = from + (ac.currentTime - startAt);
      if (sec >= until) {
        if (request.loop) {
          void this.play(request);
          return;
        }
        this.halt();
        request.onFrame(until);
        request.onEnd();
        return;
      }
      request.onFrame(Math.max(from, sec));
      this.frame = requestAnimationFrame(tick);
    };
    this.frame = requestAnimationFrame(tick);
  }

  stop(): void {
    this.generation += 1;
    this.halt();
  }

  private halt(): void {
    this.running = false;
    cancelAnimationFrame(this.frame);
    for (const node of this.nodes) {
      try {
        node.stop();
      } catch {
        /* la nota ya había terminado */
      }
    }
    this.nodes = [];
    try {
      this.piano?.stop();
    } catch {
      /* sin sonido cargado */
    }
  }
}

const PITCHES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"];

function midiName(midi: number) {
  const octave = Math.floor(midi / 12) - 1;
  return `${PITCHES[midi % 12]}${octave}`;
}
