"""Command line: `memos init`, `memos handoff`, `memos serve`, `memos api`."""
import argparse
from pathlib import Path

from memos.handoff.builder import DEFAULT_MAX_TOKENS, build_handoff_report
from memos.storage.db import Store


def main() -> None:
    parser = argparse.ArgumentParser(prog="memos")
    parser.add_argument("--repo", default=".", help="project repository (default: current folder)")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init", help="create .memos/ database for the repo")
    h = sub.add_parser("handoff", help="print or export the handoff brief")
    h.add_argument("--task", help="current task, to focus the brief")
    h.add_argument("--out", help="write Markdown to this file (e.g. for ChatGPT)")
    h.add_argument("--max-tokens", type=int, default=DEFAULT_MAX_TOKENS, help="size budget for the brief")
    sub.add_parser("serve", help="run the MCP server over stdio")
    a = sub.add_parser("api", help="run the REST API for the dashboard (local only, http://127.0.0.1:PORT)")
    a.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()

    if args.cmd == "serve":
        import os
        os.environ.setdefault("MEMOS_REPO", str(Path(args.repo).resolve()))
        from memos.mcp.server import main as serve
        serve()
        return

    if args.cmd == "api":
        import uvicorn
        from memos.api.app import create_app
        # Fixed to loopback: the API has no login and must not be reachable from the network.
        print(f"MEM-OS API for {Path(args.repo).resolve()} on http://127.0.0.1:{args.port}  (docs: /docs)")
        uvicorn.run(create_app(args.repo), host="127.0.0.1", port=args.port, log_level="warning")
        return

    store = Store(args.repo)
    if args.cmd == "init":
        gitignore = store.repo / ".gitignore"
        existing = gitignore.read_text() if gitignore.exists() else ""
        if ".memos/" not in existing:
            gitignore.write_text(existing + ("\n" if existing and not existing.endswith("\n") else "") + ".memos/\n")
        print(f"MEM-OS initialised in {store.repo / '.memos'}")
    elif args.cmd == "handoff":
        r = build_handoff_report(store, args.task, args.max_tokens)
        if args.out:
            Path(args.out).write_text(r.markdown, encoding="utf-8")
            print(f"Handoff written to {args.out} ({r.chars} chars, ~{r.est_tokens} tokens, "
                  f"{r.included} of {r.candidates} memories)")
        else:
            print(r.markdown)


if __name__ == "__main__":
    main()
