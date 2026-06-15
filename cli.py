from __future__ import annotations

import argparse
import os
import sys
from typing import Sequence

from config import settings


def _prepare_model_env() -> None:
    """Pin the HF mirror before any model library is imported."""
    os.environ.setdefault("HF_ENDPOINT", settings.hf_endpoint)


def _print_answer(answer: str, sources: list) -> None:
    print("\n=== Answer ===")
    print(answer)
    if sources:
        print("\n=== Sources ===")
        for rank, source in enumerate(sources, start=1):
            print(
                f"[{rank}] {source.doc_name} "
                f"(score={source.score:.4f}, chunk={source.chunk_id})"
            )


def _answer_query(query: str, resources) -> tuple[str, list]:
    from app.generation import generate_answer
    from app.retrieval import retrieve_sources

    sources = retrieve_sources(query, resources)
    answer = generate_answer(query, sources)
    return answer, sources


def cmd_parse(args: argparse.Namespace) -> int:
    import parse_and_chunk

    parse_and_chunk.main()
    return 0


def cmd_index(args: argparse.Namespace) -> int:
    _prepare_model_env()
    import build_index

    build_index.main()
    return 0


def cmd_batch(args: argparse.Namespace) -> int:
    _prepare_model_env()
    import run_retrieval

    run_retrieval.main()
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    _prepare_model_env()
    from app.retrieval import DEVICE, get_startup_issues

    issues = get_startup_issues()
    print(f"Device: {DEVICE}")
    if not issues:
        print("Status: ok — retrieval artifacts and LLM key are present.")
        return 0

    print("Status: not ready")
    for issue in issues:
        print(f"  - {issue}")
    return 1


def cmd_query(args: argparse.Namespace) -> int:
    _prepare_model_env()
    from app.resources import cleanup_resources, initialize_resources

    resources = initialize_resources()
    try:
        answer, sources = _answer_query(args.question.strip(), resources)
    except RuntimeError as exc:
        print(f"Retrieval not ready: {exc}", file=sys.stderr)
        return 1
    finally:
        cleanup_resources()

    _print_answer(answer, sources)
    return 0


def cmd_chat(args: argparse.Namespace) -> int:
    _prepare_model_env()
    from app.resources import cleanup_resources, initialize_resources

    resources = initialize_resources()
    print("Interactive RAG chat. Type 'exit', 'quit', or Ctrl-D to leave.")
    try:
        while True:
            try:
                query = input("\n> ").strip()
            except EOFError:
                break
            if not query:
                continue
            if query.lower() in {"exit", "quit"}:
                break
            try:
                answer, sources = _answer_query(query, resources)
            except RuntimeError as exc:
                print(f"Retrieval not ready: {exc}", file=sys.stderr)
                continue
            _print_answer(answer, sources)
    except KeyboardInterrupt:
        print()
    finally:
        cleanup_resources()
    return 0


_COMMANDS = {
    "parse": cmd_parse,
    "index": cmd_index,
    "batch": cmd_batch,
    "check": cmd_check,
    "query": cmd_query,
    "chat": cmd_chat,
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="fin-rag",
        description="Financial RAG command-line interface.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("parse", help="Parse documents in data/ into chunks.jsonl")
    subparsers.add_parser("index", help="Build BM25 + Faiss indexes and rebuild docs.db")
    subparsers.add_parser("batch", help="Run batch retrieval over the test set into outputs/result.json")
    subparsers.add_parser("check", help="Report retrieval artifact and configuration status")

    query_parser = subparsers.add_parser("query", help="Answer a single question and exit")
    query_parser.add_argument("question", help="The question to answer")

    subparsers.add_parser("chat", help="Start an interactive question-answering REPL")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    handler = _COMMANDS[args.command]
    return handler(args)


if __name__ == "__main__":
    raise SystemExit(main())
