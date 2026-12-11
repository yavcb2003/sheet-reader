"""Arranca el servidor local y abre el navegador."""

from __future__ import annotations

import argparse
import os
import sys
import threading
import time
import urllib.request
import webbrowser

import uvicorn

from sheet_reader.server import app


def main() -> None:
    parser = argparse.ArgumentParser(description="Lector de partituras de piano")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument(
        "--no-window",
        action="store_true",
        help="Solo el servidor, sin abrir el navegador.",
    )
    args = parser.parse_args()
    # pythonw.exe no tiene consola: uvicorn escribe en stdout y se cae si es None.
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")
    url = f"http://127.0.0.1:{args.port}"

    if _already_up(args.port):
        if not args.no_window:
            webbrowser.open(url)
        return

    if args.no_window:
        uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="info")
        return

    config = uvicorn.Config(app, host="127.0.0.1", port=args.port, log_level="info")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    _wait_until_up(args.port)
    webbrowser.open(url)
    try:
        while True:
            time.sleep(0.5)
    except KeyboardInterrupt:
        return


def _already_up(port: int) -> bool:
    try:
        with urllib.request.urlopen(
            f"http://127.0.0.1:{port}/api/health", timeout=0.4
        ) as response:
            return response.status == 200
    except Exception:
        return False


def _wait_until_up(port: int) -> None:
    url = f"http://127.0.0.1:{port}/api/health"
    for _ in range(80):
        try:
            with urllib.request.urlopen(url, timeout=0.4) as response:
                if response.status == 200:
                    return
        except Exception:
            time.sleep(0.1)
    raise RuntimeError("El servidor local no arrancó.")


if __name__ == "__main__":
    main()
