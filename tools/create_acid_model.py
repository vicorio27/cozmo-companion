"""Phase 0: build an "acid" Ollama model without touching any weights.

The app normally overrides the model's SYSTEM prompt with the selected
personality, so the reliable path is the unleashed ("Cozmo Hijo de Puta") personality in the
web panel. This script additionally registers a standalone model (default
``qwen-acido``) so you can test the same prompt with ``ollama run`` or with any
other client that does not send its own system message.

Usage:
    python tools/create_acid_model.py
    python tools/create_acid_model.py --base qwen3.5:4b --name qwen-acido-4b
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from companion.llm import PERSONALITIES  # noqa: E402


def build_modelfile(base: str, prompt: str) -> str:
    # A raw triple quote inside SYSTEM would terminate the Modelfile block.
    safe_prompt = prompt.replace('"""', '\\"\\"\\"')
    return (
        f"FROM {base}\n"
        "PARAMETER temperature 1.05\n"
        "PARAMETER top_p 0.95\n"
        "PARAMETER repeat_penalty 1.08\n"
        'SYSTEM """\n'
        f"{safe_prompt}\n"
        '"""\n'
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="qwen3.5:0.8B", help="base Ollama model")
    parser.add_argument("--name", default="qwen-acido", help="new Ollama model name")
    parser.add_argument(
        "--personality",
        default="unleashed",
        help="personality key from companion.llm.PERSONALITIES",
    )
    args = parser.parse_args()

    if args.personality not in PERSONALITIES:
        print(f"Unknown personality: {args.personality}", file=sys.stderr)
        return 2

    prompt = PERSONALITIES[args.personality]["prompt"]
    modelfile = build_modelfile(args.base, prompt)
    path = REPO / "models" / "QwenAcido.Modelfile"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(modelfile, encoding="utf-8")
    print(f"Wrote {path}")

    cmd = ["ollama", "create", args.name, "-f", str(path)]
    print("Running:", " ".join(cmd))
    try:
        subprocess.run(cmd, check=True)
    except FileNotFoundError:
        print("Ollama is not installed or not on PATH.", file=sys.stderr)
        return 1
    except subprocess.CalledProcessError as e:
        print(f"ollama create failed with exit code {e.returncode}", file=sys.stderr)
        return e.returncode or 1

    print(f"\nReady. Select '{args.name}' in the AI selector and the unleashed personality ('Cozmo Hijo de Puta') in the personality selector.")
    print(f"Standalone test: ollama run {args.name} \"Cuéntame un chiste\"")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
