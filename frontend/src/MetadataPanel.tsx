import type { ScoreMetadata } from "./types";

export type Draft = {
  bpm: string;
  timeSignature: string;
  useKey: boolean;
  tonic: string;
  alter: number;
  mode: "major" | "minor";
  anacrusis: string;
};

const TONICS = [
  ["C", "Do"],
  ["D", "Re"],
  ["E", "Mi"],
  ["F", "Fa"],
  ["G", "Sol"],
  ["A", "La"],
  ["B", "Si"],
] as const;

type Props = {
  metadata: ScoreMetadata;
  draft: Draft;
  saving: boolean;
  onChange: (draft: Draft) => void;
  onApply: () => void;
  onClose: () => void;
};

export function MetadataPanel({ metadata, draft, saving, onChange, onApply, onClose }: Props) {
  const missingTempo = metadata.missing.includes("bpm");
  const missingMeter = metadata.missing.includes("timeSignature");
  function patch(partial: Partial<Draft>) {
    onChange({ ...draft, ...partial });
  }

  return (
    <section className="metadata">
      <div className="metadata-head">
        <div>
          <h2>Datos de la partitura</h2>
          <p>Si el PDF no trae tempo, compás o tonalidad, escríbelos aquí. No hace falta volver a leerlo.</p>
        </div>
        <button type="button" className="text-button" onClick={onClose}>
          Cerrar
        </button>
      </div>
      {(missingTempo || missingMeter) && (
        <p className="callout">
          {missingTempo && "Falta el tempo. "}
          {missingMeter && "Falta el compás. "}
          La reproducción espera a que confirmes esos datos.
        </p>
      )}
      {metadata.warnings.map((warning) => (
        <p key={warning} className="callout">
          {warning}
        </p>
      ))}
      <div className="fields">
        <label>
          <span>Tempo (negras por minuto)</span>
          <input
            type="number"
            min={20}
            max={400}
            value={draft.bpm}
            onChange={(event) => patch({ bpm: event.target.value })}
          />
          <small>{metadata.bpmDetected ? `Detectado: ${metadata.bpmDetected}` : "No detectado. Sugerido: 80"}</small>
        </label>
        <label>
          <span>Compás</span>
          <input
            value={draft.timeSignature}
            onChange={(event) => patch({ timeSignature: event.target.value })}
          />
          <span className="chips">
            {["2/4", "3/4", "4/4", "6/8"].map((meter) => (
              <button key={meter} type="button" onClick={() => patch({ timeSignature: meter })}>
                {meter}
              </button>
            ))}
          </span>
          <small>
            {metadata.timeSignatureDetected
              ? `Detectado: ${metadata.timeSignatureDetected}`
              : `No detectado. Sugerido: ${metadata.timeSignatureSuggested}`}
          </small>
        </label>
        <fieldset>
          <legend>Tonalidad</legend>
          <label className="check">
            <input
              type="checkbox"
              checked={draft.useKey}
              onChange={(event) => patch({ useKey: event.target.checked })}
            />
            Corregir la tonalidad
          </label>
          <div className="key-row">
            <select
              value={draft.tonic}
              disabled={!draft.useKey}
              onChange={(event) => patch({ tonic: event.target.value })}
            >
              {TONICS.map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
            <select
              value={draft.alter}
              disabled={!draft.useKey}
              onChange={(event) => patch({ alter: Number(event.target.value) })}
            >
              <option value={0}>natural</option>
              <option value={1}>sostenido</option>
              <option value={-1}>bemol</option>
            </select>
            <select
              value={draft.mode}
              disabled={!draft.useKey}
              onChange={(event) => patch({ mode: event.target.value as Draft["mode"] })}
            >
              <option value="major">mayor</option>
              <option value="minor">menor</option>
            </select>
          </div>
          <small>{metadata.keyDetected ? `Detectada: ${metadata.keyDetected.name}` : "No detectada"}</small>
        </fieldset>
        <label>
          <span>Anacrusa (tiempos)</span>
          <input
            type="number"
            min={0}
            step={0.5}
            placeholder="Vacío si el primer compás está completo"
            value={draft.anacrusis}
            onChange={(event) => patch({ anacrusis: event.target.value })}
          />
          <small>
            {metadata.anacrusisDetected
              ? `Detectada: ${metadata.anacrusisBeats} tiempo(s)`
              : "No parece haber anacrusa"}
          </small>
        </label>
      </div>
      <button type="button" className="primary" onClick={onApply} disabled={saving}>
        {saving ? "Aplicando…" : "Aplicar datos"}
      </button>
    </section>
  );
}

export function draftFromMetadata(metadata: ScoreMetadata): Draft {
  const key = metadata.key ?? metadata.keyDetected;
  return {
    bpm: String(metadata.bpm ?? metadata.bpmSuggested),
    timeSignature: metadata.timeSignature ?? metadata.timeSignatureSuggested,
    useKey: false,
    tonic: key?.tonic ?? "C",
    alter: key?.alter ?? 0,
    mode: key?.mode ?? "major",
    anacrusis: metadata.anacrusisBeats == null ? "" : String(metadata.anacrusisBeats),
  };
}
