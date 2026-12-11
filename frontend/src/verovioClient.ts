export type VerovioToolkit = {
  setOptions: (options: Record<string, string | number | boolean>) => void;
  loadData: (data: string) => boolean | void;
  renderToSVG: (page: number) => string;
  getPageCount: () => number;
  getPageWithElement: (id: string) => number;
};

type VerovioModule = {
  default?: () => Promise<unknown>;
};

type VerovioEsm = {
  VerovioToolkit: new (module: unknown) => VerovioToolkit;
};

let loading: Promise<VerovioToolkit> | null = null;

export function loadToolkit(): Promise<VerovioToolkit> {
  loading ??= createToolkit();
  return loading;
}

async function createToolkit(): Promise<VerovioToolkit> {
  const wasm = (await import("verovio/wasm")) as VerovioModule;
  const esm = (await import("verovio/esm")) as VerovioEsm;
  if (!wasm.default) throw new Error("No pude cargar Verovio.");
  const module = await wasm.default();
  return new esm.VerovioToolkit(module);
}
