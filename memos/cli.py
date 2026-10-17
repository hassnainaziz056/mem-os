"""Command line: `memos init`, `memos handoff`, `memos serve`, `memos watch`, `memos timeline`."""
import argparse
from pathlib import Path

from memos.handoff.builder import build_handoff
from memos.storage.db import Store


def main() -> None:
    parser = argparse.ArgumentParser(prog="memos")
    parser.add_argument("--repo", default=".", help="project repository (default: current folder)")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init", help="create .memos/ database for the repo")
    h = sub.add_parser("handoff", help="print or export the handoff brief")
    h.add_argument("--task", help="current task, to focus the brief")
    h.add_argument("--out", help="write Markdown to this file (e.g. for ChatGPT)")
    sub.add_parser("serve", help="run the MCP server over stdio")
    w = sub.add_parser("watch", help="record Git/file events until Ctrl+C")
    w.add_argument("--interval", type=float, default=1.0, help="seconds between checks (default 1)")
    w.add_argument("--debounce", type=float, default=1.0, help="seconds a file must be quiet (default 1)")
    t = sub.add_parser("timeline", help="show recent Git/file events, newest first")
    t.add_argument("--path", help="only events for this file, or for files under this folder")
    t.add_argument("--branch", help="only events on this branch")
    t.add_argument("--limit", type=int, default=20, help="maximum number of events (default 20)")
    args = parser.parse_args()
    if args.cmd == "timeline" and args.limit < 1:
        parser.error("--limit must be a positive number")

    if args.cmd == "watch":
        from memos.observer.watcher import run
        run(args.repo, args.interval, args.debounce)
        return

    if args.cmd == "serve":
        import os
        os.environ.setdefault("MEMOS_REPO", str(Path(args.repo).resolve()))
        from memos.mcp.server import main as serve
        serve()
        return

    store = Store(args.repo)
    if args.cmd == "init":
        gitignore = store.repo / ".gitignore"
        existing = gitignore.read_text() if gitignore.exists() else ""
        if ".memos/" not in existing:
            gitignore.write_text(existing + ("\n" if existing and not existing.endswith("\n") else "") + ".memos/\n")
        print(f"MEM-OS initialised in {store.repo / '.memos'}")
    elif args.cmd == "handoff":
        text = build_handoff(store, args.task)
        if args.out:
            Path(args.out).write_text(text, encoding="utf-8")
            print(f"Handoff written to {args.out}")
        else:
            print(text)
    elif args.cmd == "timeline":
        from memos.timeline.query import format_timeline, timeline
        print(format_timeline(timeline(store, args.path, args.branch, args.limit)))


if __name__ == "__main__":
    main()
