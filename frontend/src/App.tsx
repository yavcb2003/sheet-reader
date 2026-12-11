import { useEffect, useRef, useState } from "react";
import { getEngines, getJob, getLibrary, getScore, openLibrary, updateMetadata, uploadPdf } from "./api";
import { MetadataPanel, draftFromMetadata, type Draft } from "./MetadataPanel";
import { PdfView } from "./PdfView";
import { Performance } from "./playback";
import { ScoreView } from "./ScoreView";
import { Transport } from "./Transport";
import type { Engines, JobSnapshot, LibraryEntry, NameMode, PlayMode, ScorePayload } from "./types";

export function App() {
  const [engines, setEngines] = useState<Engines | null>(null);
  const [engine, setEngine] = useState("auto");
  const [job, setJob] = useState<JobSnapshot | null>(null);
  const [score, setScore] = useState<ScorePayload | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [nameMode, setNameMode] = useState<NameMode>("solfege");
  const [withOctave, setWithOctave] = useState(false);
  const [playMode, setPlayMode] = useState<PlayMode>("continuous");
  const [loop, setLoop] = useState(false);
  const [measureIndex, setMeasureIndex] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [loadingPiano, setLoadingPiano] = useState(false);
  const [dataOpen, setDataOpen] = useState(false);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [saving, setSaving] = useState(false);
  const [recent, setRecent] = useState<LibraryEntry[]>([]);
  const fileRef = useRef<HTMLInputElement>(null);
  const player = useRef(new Performance());
  const positionRef = useRef(0);
  const loadedKey = useRef("");
  const live = useRef({
    score,
    measureIndex,
    playing,
    playMode,
    loop,
  });
  live.current = { score, measureIndex, playing, playMode, loop };

  useEffect(() => {
    void getLibrary()
      .then(setRecent)
      .catch(() => setRecent([]));
    void getEngines()
      .then((found) => {
        setEngines(found);
        if (found.preferred) setEngine(found.preferred);
      })
      .catch(() => setError("No pude conectar con el programa."));
  }, []);

  useEffect(() => {
    if (!job || job.status === "done" || job.status === "error") return;
    const timer = window.setInterval(() => {
      void getJob(job.id)
        .then(async (next) => {
          setJob(next);
          if (next.status === "done") {
            setScore(await getScore(job.id));
            setRecent(await getLibrary());
          }
          if (next.status === "error") setError(next.error);
        })
        .catch((reason: Error) => setError(reason.message));
    }, 800);
    return () => window.clearInterval(timer);
  }, [job]);

  useEffect(() => {
    if (!score || !job) return;
    const key = `${job.id}:${score.musicxml.length}:${score.metadata.bpm}:${score.metadata.timeSignature}`;
    if (loadedKey.current === key) return;
    const newPiece = !loadedKey.current.startsWith(`${job.id}:`);
    loadedKey.current = key;
    setDraft(draftFromMetadata(score.metadata));
    player.current.stop();
    setPlaying(false);
    if (newPiece) {
      setMeasureIndex(0);
      positionRef.current = 0;
    }
    if (score.metadata.missing.length > 0) setDataOpen(true);
  }, [score, job]);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      const target = event.target;
      if (target instanceof HTMLElement && target.matches("input, textarea, select")) return;
      if (event.code === "Space") {
        event.preventDefault();
        togglePlayback();
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const canPlay = Boolean(
    score &&
      !score.metadata.missing.includes("bpm") &&
      !score.metadata.missing.includes("timeSignature") &&
      score.measures.some((measure) => measure.durationSec != null),
  );

  function togglePlayback() {
    if (live.current.playing) {
      player.current.stop();
      setPlaying(false);
      return;
    }
    void startPlayback(positionRef.current);
  }

  async function startPlayback(fromSec: number) {
    const current = live.current.score;
    if (!current || !canPlayFrom(current)) return;
    const end = scoreEnd(current);
    let from = fromSec;
    if (from >= end - 0.02) from = current.measures[0]?.startSec ?? 0;
    const index = measureAt(current, from, live.current.measureIndex);
    const measure = current.measures[index];
    if (measure?.startSec == null || measure.durationSec == null) return;
    const until = live.current.playMode === "study" ? measure.startSec + measure.durationSec : end;
    positionRef.current = from;
    setMeasureIndex(index);
    setLoadingPiano(true);
    setError(null);
    try {
      await player.current.play({
        events: current.events,
        fromSec: from,
        untilSec: until,
        loop: live.current.playMode === "study" && live.current.loop,
        onFrame: (sec) => {
          positionRef.current = sec;
          const next = measureAt(current, sec, index);
          setMeasureIndex((previous) => (previous === next ? previous : next));
        },
        onEnd: () => setPlaying(false),
      });
      setPlaying(true);
    } catch {
      setPlaying(false);
      setError("No pude cargar el piano. La primera vez hace falta conexión para descargar el sonido.");
    } finally {
      setLoadingPiano(false);
    }
  }

  function seekToMeasure(index: number) {
    const current = live.current.score;
    if (!current) return;
    const bounded = clamp(index, current.measures.length);
    const start = current.measures[bounded]?.startSec;
    if (start == null) return;
    positionRef.current = start;
    setMeasureIndex(bounded);
    if (live.current.playing) void startPlayback(start);
  }

  function stopPlayback() {
    player.current.stop();
    setPlaying(false);
  }

  async function showJob(created: JobSnapshot) {
    setJob(created);
    if (created.status === "done") {
      setScore(await getScore(created.id));
      setRecent(await getLibrary());
    }
  }

  async function openFile(file: File) {
    setError(null);
    setScore(null);
    setDataOpen(false);
    stopPlayback();
    try {
      await showJob(await uploadPdf(file, engine));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "No pude abrir el PDF.");
    }
  }

  async function openRecent(id: string) {
    setError(null);
    setScore(null);
    setDataOpen(false);
    stopPlayback();
    try {
      await showJob(await openLibrary(id));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "No pude abrir la partitura guardada.");
    }
  }

  function goHome() {
    stopPlayback();
    setScore(null);
    setJob(null);
    setDataOpen(false);
    setError(null);
    void getLibrary().then(setRecent).catch(() => setRecent([]));
  }

  async function applyDraft(nextDraft = draft) {
    if (!job || !nextDraft) return;
    const bpm = Number(nextDraft.bpm);
    if (!Number.isFinite(bpm)) {
      setError("El tempo tiene que ser un número.");
      setDataOpen(true);
      return;
    }
    setSaving(true);
    try {
      const payload = await updateMetadata(job.id, {
        bpm,
        timeSignature: nextDraft.timeSignature.trim() || null,
        key: nextDraft.useKey
          ? { tonic: nextDraft.tonic, alter: nextDraft.alter, mode: nextDraft.mode }
          : null,
        anacrusisBeats: nextDraft.anacrusis.trim() === "" ? null : Number(nextDraft.anacrusis),
      });
      setScore(payload);
      setError(null);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "No pude aplicar los datos.");
      setDataOpen(true);
    } finally {
      setSaving(false);
    }
  }

  function changeMode(mode: PlayMode) {
    setPlayMode(mode);
    live.current.playMode = mode;
    if (live.current.playing) void startPlayback(positionRef.current);
  }

  function changeLoop(value: boolean) {
    setLoop(value);
    live.current.loop = value;
    if (live.current.playing && live.current.playMode === "study") {
      void startPlayback(positionRef.current);
    }
  }

  const busy = job != null && job.status !== "done" && job.status !== "error";
  const measure = score?.measures[measureIndex];
  const measureLabel = score
    ? `${measure?.number ?? measureIndex + 1}/${score.measures.length}`
    : "";

  return (
    <div
      className="app"
      onDragOver={(event) => event.preventDefault()}
      onDrop={(event) => {
        event.preventDefault();
        const file = event.dataTransfer.files[0];
        if (file) void openFile(file);
      }}
    >
      <header className={score && draft ? "topbar topbar-player" : "topbar"}>
        {!(score && draft) && (
          <button type="button" className="brand" onClick={goHome}>
            <span className="mark" aria-hidden="true" />
            <strong>Lector</strong>
          </button>
        )}
        {score && draft && (
          <Transport
            leading={
              <button type="button" className="brand" onClick={goHome}>
                <span className="mark" aria-hidden="true" />
                <strong>Lector</strong>
              </button>
            }
            trailing={
              <div className="header-actions">
                <label className="engine">
                  Motor
                  <select value={engine} onChange={(event) => setEngine(event.target.value)}>
                    <option value="auto">Automático</option>
                    <option value="audiveris" disabled={!engines?.audiveris.available}>
                      Audiveris{engines?.audiveris.available ? "" : " (no instalado)"}
                    </option>
                    <option value="oemer" disabled={!engines?.oemer.available}>
                      oemer{engines?.oemer.available ? "" : " (no instalado)"}
                    </option>
                  </select>
                </label>
                <button type="button" className="primary" onClick={() => fileRef.current?.click()}>
                  Abrir PDF
                </button>
              </div>
            }
            measureLabel={measureLabel}
            playing={playing}
            loadingPiano={loadingPiano}
            canPlay={canPlay}
            playMode={playMode}
            loop={loop}
            nameMode={nameMode}
            withOctave={withOctave}
            bpm={draft.bpm}
            onToggle={togglePlayback}
            onPlayMode={changeMode}
            onLoop={changeLoop}
            onNameMode={setNameMode}
            onOctave={setWithOctave}
            onBpm={(value) => setDraft({ ...draft, bpm: value })}
            onApplyBpm={() => void applyDraft()}
            onOpenData={() => setDataOpen((open) => !open)}
          />
        )}
        {!(score && draft) && (
        <div className="header-actions">
          <label className="engine">
            Motor
            <select value={engine} onChange={(event) => setEngine(event.target.value)}>
              <option value="auto">Automático</option>
              <option value="audiveris" disabled={!engines?.audiveris.available}>
                Audiveris{engines?.audiveris.available ? "" : " (no instalado)"}
              </option>
              <option value="oemer" disabled={!engines?.oemer.available}>
                oemer{engines?.oemer.available ? "" : " (no instalado)"}
              </option>
            </select>
          </label>
          <button type="button" className="primary" onClick={() => fileRef.current?.click()}>
            Abrir PDF
          </button>
        </div>
        )}
        <input
          ref={fileRef}
          type="file"
          accept="application/pdf,.pdf"
          hidden
          onChange={(event) => {
            const file = event.target.files?.[0];
            if (file) void openFile(file);
            event.target.value = "";
          }}
        />
      </header>

      {error && <p className="banner">{error}</p>}

      {score && dataOpen && draft && (
        <MetadataPanel
          metadata={score.metadata}
          draft={draft}
          saving={saving}
          onChange={setDraft}
          onApply={() => void applyDraft()}
          onClose={() => setDataOpen(false)}
        />
      )}

      {busy && job && (
        <section className="progress" aria-live="polite">
          <h2>Leyendo la partitura…</h2>
          <div
            className="progress-track"
            role="progressbar"
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={job.progress}
          >
            <span style={{ width: `${job.progress}%` }} />
          </div>
          <p>{job.message}</p>
        </section>
      )}

      {!score && !busy && (
        <section className="welcome">
          <div className="staff-art" aria-hidden="true" />
          <h1>Suelta un PDF de piano impreso</h1>
          <p>
            La partitura se transcribe, se muestra con el compás resaltado y se puede oír seguida o de
            compás en compás. Si falta el tempo u otro dato, se escribe a mano.
          </p>
          <div className="welcome-actions">
            <button type="button" className="primary" onClick={() => fileRef.current?.click()}>
              Abrir PDF
            </button>
          </div>
          {recent.length > 0 && (
            <div className="recent">
              <h2>Últimos PDF</h2>
              <ul>
                {recent.map((item) => (
                  <li key={item.id}>
                    <button type="button" onClick={() => void openRecent(item.id)}>
                      <strong>{item.title || item.filename}</strong>
                      <small>{item.filename}</small>
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          )}
          {engines && !engines.preferred && (
            <p className="muted">Para leer un PDF instala Audiveris, o el extra de Python <code>omr</code>.</p>
          )}
        </section>
      )}

      {score && !busy && (
        <main className="stage">
          <PdfView jobId={job?.hasPdf ? job.id : null} />
          <ScoreView
            musicxml={score.musicxml}
            notes={score.notes}
            measures={score.measures}
            measureIndex={measureIndex}
            nameMode={nameMode}
            withOctave={withOctave}
            onSeek={seekToMeasure}
          />
        </main>
      )}

    </div>
  );
}

function canPlayFrom(score: ScorePayload) {
  return (
    !score.metadata.missing.includes("bpm") &&
    !score.metadata.missing.includes("timeSignature") &&
    score.measures.some((measure) => measure.durationSec != null)
  );
}

function scoreEnd(score: ScorePayload) {
  const last = score.measures[score.measures.length - 1];
  if (!last || last.startSec == null || last.durationSec == null) return 0;
  return last.startSec + last.durationSec;
}

function measureAt(score: ScorePayload, sec: number, fallback: number) {
  const index = score.measures.findIndex((measure) => {
    if (measure.startSec == null || measure.durationSec == null) return false;
    return sec >= measure.startSec && sec < measure.startSec + measure.durationSec - 0.0001;
  });
  if (index >= 0) return index;
  return fallback;
}

function clamp(index: number, length: number) {
  return Math.min(length - 1, Math.max(0, index));
}
