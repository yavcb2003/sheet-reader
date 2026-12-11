import { useEffect, useRef, useState } from "react";

export function PdfView({ jobId }: { jobId: string | null }) {
  const pagesRef = useRef<HTMLDivElement>(null);
  const [message, setMessage] = useState("Esta pieza no tiene PDF.");

  useEffect(() => {
    const pages = pagesRef.current;
    if (!pages) return;
    pages.replaceChildren();
    if (!jobId) {
      setMessage("Esta pieza no tiene PDF. Puedes comparar aquí cuando abras uno.");
      return;
    }
    let cancelled = false;
    setMessage("Abriendo el PDF…");
    void renderPdf(jobId, pages, () => cancelled)
      .then(() => {
        if (!cancelled) setMessage("");
      })
      .catch(() => {
        if (!cancelled) setMessage("No pude mostrar el PDF.");
      });
    return () => {
      cancelled = true;
    };
  }, [jobId]);

  return (
    <section className="pane pdf-pane">
      <header className="pane-head">
        <h2>PDF original</h2>
      </header>
      {message && <p className="muted empty-copy">{message}</p>}
      <div className="pdf-pages" ref={pagesRef} />
    </section>
  );
}

async function renderPdf(jobId: string, pages: HTMLDivElement, cancelled: () => boolean) {
  const pdfjs = await import("pdfjs-dist");
  const worker = await import("pdfjs-dist/build/pdf.worker.min.mjs?url");
  pdfjs.GlobalWorkerOptions.workerSrc = worker.default;
  const response = await fetch(`/api/jobs/${jobId}/pdf`);
  if (!response.ok) throw new Error("pdf");
  const data = new Uint8Array(await response.arrayBuffer());
  const document = await pdfjs.getDocument({ data }).promise;
  for (let number = 1; number <= document.numPages; number += 1) {
    if (cancelled()) return;
    const page = await document.getPage(number);
    const unscaled = page.getViewport({ scale: 1 });
    const scale = Math.min(1.8, Math.max(0.6, (pages.clientWidth - 28) / unscaled.width));
    const viewport = page.getViewport({ scale });
    const canvas = documentCreateCanvas(viewport.width, viewport.height);
    pages.appendChild(canvas);
    const context = canvas.getContext("2d");
    if (!context) continue;
    await page.render({ canvasContext: context, viewport }).promise;
  }
}

function documentCreateCanvas(width: number, height: number) {
  const canvas = document.createElement("canvas");
  canvas.width = Math.floor(width);
  canvas.height = Math.floor(height);
  return canvas;
}
