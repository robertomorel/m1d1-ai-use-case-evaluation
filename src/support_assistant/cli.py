"""Interactive demo: type customer messages, see the answer and which layer handled it."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import TextIO

from .classifier import IntentClassifier
from .config import KNOWLEDGE_DIR, LOG_PATH
from .retrieval import KnowledgeBase
from .router import SupportRouter


def build_router(offline: bool, log_path: Path | None) -> SupportRouter:
    if offline:
        from .offline import OfflineLLM
        llm = OfflineLLM()
    else:
        from .llm import AnthropicClient
        llm = AnthropicClient()
    return SupportRouter(KnowledgeBase.load(KNOWLEDGE_DIR), IntentClassifier.load_default(), llm, log_path)


def main(argv: list[str] | None = None, stdin: TextIO = sys.stdin, stdout: TextIO = sys.stdout) -> int:
    parser = argparse.ArgumentParser(description="Example Store support assistant (hybrid prototype)")
    parser.add_argument("--offline", action="store_true", help="use a canned LLM stand-in (no API key needed)")
    parser.add_argument("--log", type=Path, default=LOG_PATH, help="decision log (JSONL)")
    args = parser.parse_args(argv)

    router = build_router(args.offline, args.log)
    interactive = stdin.isatty()
    if interactive:
        print("Example Store assistant. Type your message (Ctrl-D to quit).", file=stdout)
    while True:
        if interactive:
            print("\nyou> ", end="", file=stdout, flush=True)
        line = stdin.readline()
        if not line:
            break
        if interactive is False and not line.strip():
            continue
        r = router.handle(line.rstrip("\n"))
        print(f"bot> {r.text}", file=stdout)
        conf = "-" if r.confidence is None else f"{r.confidence:.2f}"
        print(f"     [layer={r.layer} intent={r.intent or '-'} confidence={conf} "
              f"sources={','.join(r.sources) or '-'} escalated={r.escalated}]", file=stdout)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
