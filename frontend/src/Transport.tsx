import type { ReactNode } from "react";
import type { NameMode, PlayMode } from "./types";

type Props = {
  leading?: ReactNode;
  trailing?: ReactNode;
  measureLabel: string;
  playing: boolean;
  loadingPiano: boolean;
  canPlay: boolean;
  playMode: PlayMode;
  loop: boolean;
  nameMode: NameMode;
  withOctave: boolean;
  bpm: string;
  onToggle: () => void;
  onPlayMode: (mode: PlayMode) => void;
  onLoop: (loop: boolean) => void;
  onNameMode: (mode: NameMode) => void;
  onOctave: (value: boolean) => void;
  onBpm: (value: string) => void;
  onApplyBpm: () => void;
  onOpenData: () => void;
};

export function Transport(props: Props) {
  return (
    <div className="transport">
      <div className="transport-side">
        {props.leading}
        <strong className="measure-label" title={`Compás ${props.measureLabel.replace("/", " de ")}`}>
          {props.measureLabel}
        </strong>
        <div className="segmented" role="radiogroup" aria-label="Modo de reproducción">
          <button
            type="button"
            aria-pressed={props.playMode === "continuous"}
            onClick={() => props.onPlayMode("continuous")}
          >
            Continua
          </button>
          <button
            type="button"
            aria-pressed={props.playMode === "study"}
            onClick={() => props.onPlayMode("study")}
          >
            Estudio
          </button>
        </div>
        <label className="check loop">
          <input
            type="checkbox"
            checked={props.loop}
            disabled={props.playMode !== "study"}
            onChange={(event) => props.onLoop(event.target.checked)}
          />
          Repetir
        </label>
      </div>

      <button
        type="button"
        className="play"
        disabled={!props.canPlay || props.loadingPiano}
        aria-label={props.playing ? "Pausa" : "Reproducir"}
        onClick={props.onToggle}
      >
        {props.playing ? <PauseIcon /> : <PlayIcon />}
      </button>

      <div className="transport-side">
        <div className="segmented" role="radiogroup" aria-label="Nombres de las notas">
          {(
            [
              ["off", "Ocultar"],
              ["solfege", "Do re mi"],
              ["letter", "Letras"],
            ] as const
          ).map(([mode, label]) => (
            <button
              key={mode}
              type="button"
              aria-pressed={props.nameMode === mode}
              onClick={() => props.onNameMode(mode)}
            >
              {label}
            </button>
          ))}
        </div>
        <label className="check">
          <input
            type="checkbox"
            checked={props.withOctave}
            disabled={props.nameMode === "off"}
            onChange={(event) => props.onOctave(event.target.checked)}
          />
          Octava
        </label>
        <label className="bpm">
          <span>BPM</span>
          <input
            type="number"
            min={20}
            max={400}
            value={props.bpm}
            onChange={(event) => props.onBpm(event.target.value)}
            onBlur={props.onApplyBpm}
            onKeyDown={(event) => {
              if (event.key === "Enter") props.onApplyBpm();
            }}
          />
        </label>
        <button type="button" className="ghost" onClick={props.onOpenData}>
          Datos
        </button>
        {props.trailing}
      </div>
    </div>
  );
}

function PlayIcon() {
  return (
    <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
      <path d="M8 5.5v13l11-6.5z" fill="currentColor" />
    </svg>
  );
}

function PauseIcon() {
  return (
    <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
      <path d="M6 5h4.2v14H6zM13.8 5H18v14h-4.2z" fill="currentColor" />
    </svg>
  );
}
