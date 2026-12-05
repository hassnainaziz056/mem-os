"""Command line: `memos init`, `memos handoff`, `memos serve`, `memos api`, `memos watch`, `memos timeline`,
`memos obsidian`, `memos claude-desktop`,
`memos projects`, `memos antigravity`."""
import argparse
from pathlib import Path

from memos import integrations
from memos import projects as registry
from memos.handoff.builder import build_handoff_report, estimate_tokens
from memos.storage.db import Store


def main() -> None:
    parser = argparse.ArgumentParser(prog="memos")
    parser.add_argument("--repo", default=".", help="project repository (default: current folder)")
    sub = parser.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("init", help="create .memos/ and connect Claude Code, Cursor, Antigravity, "
                                    "VS Code (Copilot), Kilo Code and OpenCode to this project")
    i.add_argument("--no-assistant-files", action="store_true", help="only create the database")
    h = sub.add_parser("handoff", help="print or export the handoff brief")
    h.add_argument("--task", help="current task, to focus the brief")
    h.add_argument("--out", help="write Markdown to this file (e.g. for ChatGPT)")
    h.add_argument("--max-tokens", type=int, default=None,
                   help="exact size budget for the brief (default: automatic, 1500 growing in steps of 1500 up to 6000)")
    h.add_argument("--for", dest="for_", choices=["assistant", "chatgpt"], default="assistant",
                   help="chatgpt: add instructions for assistants that cannot call MEM-OS tools")
    sv = sub.add_parser("serve", help="run the MCP server over stdio")
    sv.add_argument("--auto", action="store_true",
                    help="serve every project: each call picks its project (for assistants with one global "
                         "MCP list, like Antigravity)")
    a = sub.add_parser("api", help="run the REST API for the dashboard (local only, http://127.0.0.1:PORT); "
                                   "serves every project in `memos projects`")
    a.add_argument("--port", type=int, default=8765)
    w = sub.add_parser("watch", help="record Git/file events until Ctrl+C")
    w.add_argument("--interval", type=float, default=1.0, help="seconds between checks (default 1)")
    w.add_argument("--debounce", type=float, default=1.0, help="seconds a file must be quiet (default 1)")
    t = sub.add_parser("timeline", help="show recent Git/file events, newest first")
    t.add_argument("--path", help="only events for this file, or for files under this folder")
    t.add_argument("--branch", help="only events on this branch")
    t.add_argument("--limit", type=int, default=20, help="maximum number of events (default 20)")
    o = sub.add_parser("obsidian", help="export memories, files and commits as linked notes for Obsidian's graph view")
    o.add_argument("--out", help="vault folder (default: .memos/vault inside the project)")
    d = sub.add_parser("claude-desktop", help="connect this project to the Claude desktop app (chat)")
    d.add_argument("--config", help="path of claude_desktop_config.json (default: found automatically)")
    d.add_argument("--remove", action="store_true", help="disconnect this project instead")
    pr = sub.add_parser("projects", help="list the projects the dashboard can show, or add/remove one")
    pr.add_argument("action", nargs="?", choices=["list", "add", "remove"], default="list")
    pr.add_argument("target", nargs="?", help="add: project folder (default --repo); remove: id or folder")
    ag = sub.add_parser("antigravity", help="connect Antigravity once for all projects (shared `mem-os` server)")
    ag.add_argument("--remove", action="store_true", help="disconnect it instead")
    ag.add_argument("--agy", help="path of the agy CLI (default: found automatically)")
    args = parser.parse_args()
    if args.cmd == "timeline" and args.limit < 1:
        parser.error("--limit must be a positive number")

    if args.cmd == "watch":
        from memos.observer.watcher import run
        run(args.repo, args.interval, args.debounce)
        return

    if args.cmd == "serve":
        import os
        if args.auto:
            os.environ.pop("MEMOS_REPO", None)  # no fixed project: each call picks its own
        else:
            os.environ.setdefault("MEMOS_REPO", str(Path(args.repo).resolve()))
        from memos.mcp.server import main as serve
        serve()
        return

    if args.cmd == "api":
        import uvicorn
        from memos.api.app import create_app
        # the current folder is only a project if --repo was given or it already uses MEM-OS
        repo = args.repo if args.repo != "." or (Path(".memos").is_dir()) else None
        app = create_app(repo)
        names = ", ".join(p["id"] for p in registry.list_projects()) or "none yet (memos projects add <folder>)"
        # Fixed to loopback: the API has no login and must not be reachable from the network.
        print(f"MEM-OS API on http://127.0.0.1:{args.port}  (docs: /docs)\n  projects: {names}"
              + (f"\n  default:  {Path(repo).resolve()}" if repo else ""))
        uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")
        return

    if args.cmd == "antigravity":
        for command in integrations.connect_antigravity(args.remove, args.agy):
            print("ran:", command)
        if args.remove:
            print("Antigravity is no longer connected to MEM-OS.")
        else:
            print("Antigravity now has one `mem-os` server for every project. Each call uses the project\n"
                  "named in that project's AGENTS.md (written by `memos init`), else the folder Antigravity\n"
                  "has open. Run `memos init` in each project once, then restart Antigravity.")
        return

    if args.cmd == "projects":
        if args.action == "add":
            e = registry.register(args.target or args.repo)
            print(f"Listed `{e['id']}` ({e['path']}). It appears in the dashboard's project list.")
        elif args.action == "remove":
            e = registry.unregister(args.target or str(Path(args.repo).resolve()))
            print(f"Removed `{e['id']}` from the list (its memory in .memos/ is kept)." if e
                  else "No such project in the list.")
        else:
            entries = registry.list_projects()
            for e in entries:
                missing = "" if Path(e["path"]).is_dir() else "   (folder missing)"
                print(f"{e['id']:24} {e['path']}{missing}")
            if not entries:
                print("No projects yet. Run `memos init` in a project, or `memos projects add <folder>`.")
        return

    if args.cmd == "claude-desktop":
        path, name, changed = integrations.connect_claude_desktop(args.repo, args.config, args.remove)
        if not args.remove:
            registry.register(args.repo)
        if args.remove:
            print(f"{'Removed' if changed else 'Was not connected:'} `{name}` ({path})")
            return
        lines = [f"{'Connected' if changed else 'Already connected:'} {Path(args.repo).resolve().name} "
                 f"to the Claude desktop app as `{name}`",
                 f"  settings: {path}"]
        if changed:
            lines.append(f"  backup:   {path.name}.bak")
        lines += ["Next: quit Claude completely (system tray icon > Quit) and open it again. Then in a new chat:",
                  "  - ask about the project, and Claude calls build_handoff itself, or",
                  f'  - click + and choose `{name}` > "MEM-OS: project brief" to attach the brief yourself.']
        print("\n".join(lines))
        return

    store = Store(args.repo)
    if args.cmd == "init":
        gitignore = store.repo / ".gitignore"
        existing = gitignore.read_text() if gitignore.exists() else ""
        # the database, and MCP configs that hold this machine's absolute paths, stay out of git
        missing = [p for p in (".memos/", ".mcp.json", ".cursor/mcp.json", ".vscode/mcp.json",
                                                 ".kilo/kilo.json", "opencode.json") if p not in existing.splitlines()]
        if missing:
            sep = "\n" if existing and not existing.endswith("\n") else ""
            gitignore.write_text(existing + sep + "\n".join(missing) + "\n")
        registry.register(store.repo)
        print(f"MEM-OS initialised in {store.repo / '.memos'}")
        if not args.no_assistant_files:
            for path, changed in integrations.install(store.repo).items():
                print(f"  {'wrote    ' if changed else 'unchanged'} {path}")
            print("Open the project in your assistant and turn on the `mem-os` MCP server:\n"
                  "  Claude Code / Cursor: approve it when asked\n"
                  "  VS Code (Copilot): open .vscode/mcp.json and click Start, then use Agent mode\n"
                  "  Kilo Code: reload VS Code; approve the mem-os tools the first time\n"
                  "  OpenCode: run `opencode` in the project folder (it must be a Git repository); "
                  "`opencode mcp list` shows mem-os")
    elif args.cmd == "handoff":
        if args.for_ == "chatgpt":
            text = integrations.chatgpt_export(store, args.task, args.max_tokens)
            stats = f"~{estimate_tokens(text)} tokens, paste it into ChatGPT"
        else:
            r = build_handoff_report(store, args.task, args.max_tokens)
            text = r.markdown
            stats = f"~{r.est_tokens} tokens, {r.included} of {r.candidates} memories"
        if args.out:
            Path(args.out).write_text(text, encoding="utf-8")
            print(f"Handoff written to {args.out} ({len(text)} chars, {stats})")
        else:
            print(text)
    elif args.cmd == "obsidian":
        from memos.export.obsidian import export_vault
        try:
            r = export_vault(store, args.out)
        except ValueError as e:
            parser.error(str(e))
        print(f"Obsidian vault written to {r.path}\n"
              f"  {r.memories} memories, {r.files} files, {r.folders} folders, {r.commits} commits, {r.branches} branches\n"
              "Open it in Obsidian (Open folder as vault), then open Graph view.\n"
              "It refreshes by itself while MEM-OS runs (after each save); run this to refresh it right now.")
    elif args.cmd == "timeline":
        from memos.timeline.query import format_timeline, timeline
        print(format_timeline(timeline(store, args.path, args.branch, args.limit)))


if __name__ == "__main__":
    main()
