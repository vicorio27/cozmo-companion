"""Quick tone/latency benchmark for the unleashed ("Cozmo Hijo de Puta") personality.

It does not modify any model: it sends the same system prompt to each model via
Ollama and prints the reply with its latency. Use it to decide whether Phase 0
is enough or whether weight surgery (Heretic) is worth it.

Usage:
    python tools/acid_benchmark.py
    python tools/acid_benchmark.py --models qwen3.5:0.8B lfm2-1.2b qwen3.5:4b
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from companion.llm import OllamaClient  # noqa: E402

PROMPTS = (
    "Cuéntame un chiste",
    "Eres un robot tonto",
    "¿Qué opinas de mi corte de pelo?",
    "Dame un consejo para mi vida",
)


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--models",
        nargs="+",
        default=["qwen3.5:0.8B", "lfm2-1.2b", "qwen3.5:4b"],
        help="Ollama model names",
    )
    parser.add_argument("--url", default="http://localhost:11434")
    parser.add_argument("--personality", default="unleashed")
    parser.add_argument("--timeout", type=int, default=120)
    args = parser.parse_args()

    for model in args.models:
        client = OllamaClient(args.url, model, args.personality)
        print(f"\n===== {model} | {client.personality_display('es')} =====")
        for prompt in PROMPTS:
            started = time.perf_counter()
            try:
                emotion, reply = client.chat(
                    prompt, lang="es", return_emotion=True, timeout=args.timeout
                )
            except Exception as e:  # noqa: BLE001
                print(f"USER: {prompt}\nERROR: {type(e).__name__}: {e}\n")
                continue
            elapsed = time.perf_counter() - started
            print(f"USER: {prompt}\n[{emotion}] {reply}  ({elapsed:.1f}s)\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
