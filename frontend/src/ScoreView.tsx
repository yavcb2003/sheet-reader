import { useEffect, useRef, useState, type MouseEvent } from "react";
import { placeLabels, type LabelBox } from "./labels";
import type { MeasureSpan, NameMode, NoteLabel } from "./types";
import { loadToolkit, type VerovioToolkit } from "./verovioClient";

type Props = {
  musicxml: string;
  notes: NoteLabel[];
  measures: MeasureSpan[];
  measureIndex: number;
  nameMode: NameMode;
  withOctave: boolean;
  onSeek: (index: number) => void;
};

export function ScoreView({
  musicxml,
  notes,
  measures,
  measureIndex,
  nameMode,
  withOctave,
  onSeek,
}: Props) {
  const sheetRef = useRef<HTMLDivElement>(null);
  const toolkitRef = useRef<VerovioToolkit | null>(null);
  const [svg, setSvg] = useState("");
  const [labels, setLabels] = useState<{ id: string; text: string; x: number; y: number }[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const sheet = sheetRef.current;
    if (!sheet) return;
    let cancelled = false;
    setError(null);
    void loadToolkit()
      .then((toolkit) => {
        if (cancelled) return;
        toolkitRef.current = toolkit;
        const width = Math.max(640, sheet.clientWidth - 24);
        toolkit.setOptions({
          scale: 42,
          pageWidth: Math.round(width * (100 / 42)),
          pageHeight: 80000,
          adjustPageHeight: true,
          footer: "none",
          header: "none",
          pageMarginTop: 160,
          pageMarginBottom: 90,
          pageMarginLeft: 70,
          pageMarginRight: 70,
          spacingStaff: 16,
        });
        toolkit.loadData(musicxml);
        const count = Math.max(1, toolkit.getPageCount());
        const pages: string[] = [];
        for (let page = 1; page <= count; page += 1) pages.push(toolkit.renderToSVG(page));
        setSvg(pages.join(""));
      })
      .catch(() => {
        if (!cancelled) setError("No pude dibujar la partitura.");
      });
    return () => {
      cancelled = true;
    };
  }, [musicxml]);

  useEffect(() => {
    const sheet = sheetRef.current;
    if (!sheet || !svg) return;
    paintMeasure(sheet, measures[measureIndex]?.ids ?? []);
    sheet.querySelector(".measure-highlight")?.scrollIntoView({ block: "nearest", inline: "nearest" });
    setLabels(readLabels(sheet, notes, nameMode, withOctave));
  }, [svg, measureIndex, measures, notes, nameMode, withOctave]);

  useEffect(() => {
    const sheet = sheetRef.current;
    if (!sheet) return;
    const observer = new ResizeObserver(() => {
      setLabels(readLabels(sheet, notes, nameMode, withOctave));
    });
    observer.observe(sheet);
    return () => observer.disconnect();
  }, [notes, nameMode, withOctave, svg]);

  function seekFromClick(event: MouseEvent<HTMLDivElement>) {
    const sheet = sheetRef.current;
    if (!sheet) return;
    const marked = (event.target as Element | null)?.closest("[id]");
    const id = marked?.getAttribute("id");
    if (id) {
      const byId = measures.findIndex((measure) => measure.ids.includes(id));
      if (byId >= 0) {
        onSeek(byId);
        return;
      }
      const note = notes.find((item) => item.id === id);
      if (note) {
        const byNumber = measures.findIndex((measure) => measure.number === note.measure);
        if (byNumber >= 0) {
          onSeek(byNumber);
          return;
        }
      }
    }
    const x = event.clientX;
    const y = event.clientY;
    const hit = measures.findIndex((measure) =>
      measure.ids.some((measureId) => {
        const element = sheet.querySelector(`#${CSS.escape(measureId)}`);
        if (!(element instanceof SVGGraphicsElement)) return false;
        const box = element.getBoundingClientRect();
        return x >= box.left && x <= box.right && y >= box.top && y <= box.bottom;
      }),
    );
    if (hit >= 0) onSeek(hit);
  }

  return (
    <section className="pane score-pane">
      <header className="pane-head">
        <h2>Partitura</h2>
      </header>
      {error && <p className="banner">{error}</p>}
      <div className="score-scroll">
        <div className="sheet" ref={sheetRef} onClick={seekFromClick}>
          <div className="sheet-svg" dangerouslySetInnerHTML={{ __html: svg }} />
          {nameMode !== "off" && (
            <div className="note-names">
              {labels.map((label) => (
                <span key={label.id} style={{ left: label.x, top: label.y }}>
                  {label.text}
                </span>
              ))}
            </div>
          )}
        </div>
      </div>
    </section>
  );
}

function paintMeasure(svg: ParentNode, ids: string[]) {
  svg.querySelectorAll(".measure-highlight").forEach((node) => node.remove());
  for (const id of ids) {
    const group = svg.querySelector(`#${CSS.escape(id)}`);
    if (!(group instanceof SVGGraphicsElement)) continue;
    let box: DOMRect;
    try {
      box = group.getBBox();
    } catch {
      continue;
    }
    const rect = document.createElementNS("http://www.w3.org/2000/svg", "rect");
    rect.setAttribute("class", "measure-highlight");
    rect.setAttribute("x", String(box.x - 8));
    rect.setAttribute("y", String(box.y - 10));
    rect.setAttribute("width", String(box.width + 16));
    rect.setAttribute("height", String(box.height + 20));
    group.insertBefore(rect, group.firstChild);
  }
}

function readLabels(
  sheet: HTMLElement,
  notes: NoteLabel[],
  mode: NameMode,
  withOctave: boolean,
): { id: string; text: string; x: number; y: number }[] {
  if (mode === "off") return [];
  const origin = sheet.getBoundingClientRect();
  const boxes: LabelBox[] = [];
  for (const note of notes) {
    const element = sheet.querySelector(`#${CSS.escape(note.id)}`);
    if (!element) continue;
    const rect = element.getBoundingClientRect();
    if (rect.width < 1 || rect.height < 1) continue;
    const name = mode === "solfege" ? note.solfege : note.letter;
    boxes.push({
      id: note.id,
      text: withOctave ? `${name}${note.octave}` : name,
      cx: rect.left + rect.width / 2 - origin.left,
      top: rect.top - origin.top,
    });
  }
  return placeLabels(boxes);
}
