#!/usr/bin/env python
"""Cozmo Companion launcher.

Usage:
    python run.py                     # start on http://127.0.0.1:8000
    python run.py --port 9000
    python run.py --lang en --ollama-model llama3.2
    python run.py --no-browser
"""
from __future__ import annotations

import argparse
import errno
import logging
import socket
import sys
import threading
import webbrowser


def _port_free(host: str, port: int) -> bool:
    """True if ``port`` can be bound for ``host`` (both IP families when local).

    On this machine Docker/WSL listens on IPv6 ``::1:8000`` while the panel
    binds IPv4 ``127.0.0.1`` — so ``localhost:8000`` hits Docker (404) even
    though an IPv4 bind would succeed. A local port counts as busy when it is
    taken on either family.
    """
    if host in ("", "0.0.0.0", "127.0.0.1", "localhost", "::", "::1"):
        probes = [(socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")]
    elif ":" in host:
        probes = [(socket.AF_INET6, host)]
    else:
        probes = [(socket.AF_INET, host)]
    for family, address in probes:
        sock = socket.socket(family, socket.SOCK_STREAM)
        try:
            sock.bind((address, port))
        except OSError as exc:
            # Family/address unsupported on this machine: not a real conflict.
            if exc.errno in (errno.EAFNOSUPPORT, errno.EADDRNOTAVAIL) or getattr(
                exc, "winerror", None
            ) in (10047, 10049):
                continue
            return False
        finally:
            sock.close()
    return True


def find_free_port(host: str, port: int, attempts: int = 20):
    """First free port at or after ``port``, or None if none in range."""
    for candidate in range(port, min(port + attempts, 65536)):
        if _port_free(host, candidate):
            return candidate
    return None


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Cozmo Companion — reemplazo moderno de la app de Cozmo (pycozmo + web)"
    )
    parser.add_argument("--host", default=None, help="Host/interface (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=None, help="Port (default: 8000)")
    parser.add_argument("--lang", choices=["es", "en"], default=None, help="UI/log language")
    parser.add_argument("--ollama-url", default=None, help="Ollama base URL")
    parser.add_argument("--ollama-model", default=None, help="Ollama model (default: phi3)")
    parser.add_argument(
        "--personality",
        default=None,
        help="Personality key (default: unleashed — the rude bastard pet; others: default=friendly, ted, pirate, sage, roast, anime, depressed, baby)",
    )
    parser.add_argument("--vosk-model", default=None, help="Path to a Vosk model directory")
    parser.add_argument("--fps", type=float, default=None, help="Camera frames per second (default: 5)")
    parser.add_argument("--no-browser", action="store_true", help="Do not open the browser")
    parser.add_argument(
        "--sim",
        action="store_true",
        help="Run against the Cozmo software twin (simulated hardware, no physical robot)",
    )
    parser.add_argument("--tls-cert", default=None, help="TLS certificate PEM (enables HTTPS; needed for phone mic on LAN)")
    parser.add_argument("--tls-key", default=None, help="TLS private key PEM (pair with --tls-cert)")
    parser.add_argument("--log-level", default="INFO", help="DEBUG, INFO, WARNING...")
    return parser.parse_args(argv)


def main(argv=None) -> int:
    # Windows consoles default to cp1252 which cannot print emojis.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    args = parse_args(argv)

    logging.basicConfig(
        level=getattr(logging, args.log_level.upper(), logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )

    # Deferred imports so --help works even without dependencies installed.
    try:
        import uvicorn
    except ImportError:
        print("Faltan dependencias. Instálalas con:\n    pip install -r requirements.txt")
        return 1

    from companion.config import Config
    from companion.server import create_app

    config = Config()
    if args.host:
        config.host = args.host
    if args.port:
        config.port = args.port
    if args.lang:
        config.language = args.lang
    if args.ollama_url:
        config.ollama_url = args.ollama_url
    if args.ollama_model:
        config.ollama_model = args.ollama_model
    if args.personality:
        config.personality = args.personality
    if args.vosk_model:
        from pathlib import Path
        config.vosk_model = Path(args.vosk_model)
    if args.fps:
        config.camera_fps = args.fps
    if args.sim:
        # Starts in an isolated twin session; accepting it merges into the
        # canonical data/companion.db + data/settings.json for the real robot.
        config.sim_mode = True

    # If the configured port is taken (Docker/WSL often owns 8000), fall back
    # to the next free one instead of dying with a bind error or a foreign 404.
    requested_port = config.port
    chosen_port = find_free_port(config.host, requested_port)
    if chosen_port is None:
        print(f"No hay puerto libre entre {requested_port} y {requested_port + 19}. "
              "Pasa otro con --port N.")
        return 2
    if chosen_port != requested_port:
        print(f"⚠ Puerto {requested_port} ocupado (p. ej. Docker/WSL); "
              f"uso el {chosen_port}. Pasa --port N para elegir otro.")
        config.port = chosen_port

    scheme = "https" if (args.tls_cert and args.tls_key) else "http"
    # Browsers on this PC should use 127.0.0.1 (localhost may resolve to
    # Docker's IPv6 listener); uvicorn itself still binds config.host.
    display_host = config.host
    if display_host in ("", "0.0.0.0", "::", "localhost"):
        display_host = "127.0.0.1"
    if ":" in display_host and not display_host.startswith("["):
        display_host = f"[{display_host}]"
    url = f"{scheme}://{display_host}:{config.port}"
    print(f"""
    🤖 Cozmo Companion
    ─────────────────────────────────────────
    Panel web:   {url}
    Idioma:      {config.language}
    LLM:         {config.ollama_model} @ {config.ollama_url}
    Voz (Vosk):  {config.vosk_model or 'no encontrado'}
    Robot:       {'🧪 GEMELO LÓGICO (simulación, sin robot físico)' if config.sim_mode else 'hardware real (WiFi)'}
    Datos:       {config.data_dir}
    ─────────────────────────────────────────
    {'Prueba aquí los cambios antes de bajarlos al Cozmo físico.' if config.sim_mode else 'Conecta tu PC a la WiFi de Cozmo y pulsa «Conectar» en la web.'}
    """)

    if not args.no_browser:
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()

    app = create_app(config)
    uvicorn.run(
        app, host=config.host, port=config.port,
        log_level=args.log_level.lower(),
        ssl_certfile=args.tls_cert or None,
        ssl_keyfile=args.tls_key or None,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
