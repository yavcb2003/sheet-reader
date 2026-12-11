/// <reference types="vite/client" />

declare module "verovio/wasm" {
  const createVerovioModule: () => Promise<unknown>;
  export default createVerovioModule;
}

declare module "verovio/esm" {
  export class VerovioToolkit {
    constructor(module: unknown);
    setOptions(options: Record<string, string | number | boolean>): void;
    loadData(data: string): boolean;
    renderToSVG(page: number): string;
    getPageCount(): number;
    getPageWithElement(id: string): number;
  }
}
