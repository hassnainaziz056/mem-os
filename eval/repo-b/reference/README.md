# Reference solutions (tooling validation only)

These files are **never copied into a run** and never shown to Claude Code or Cursor. `eval/tests`
uses them to prove that every Repo B midpoint check and hidden acceptance test is passable, and
that each one fails before the work is done.

- `<sid>/midpoint/`: files layered on the scenario's start state to reach the fixed midpoint.
  The S7 and S8 midpoints are the start state itself, so they have no files.
- `<sid>/final/`: files layered on top of that to complete the continuation task.

They are one possible solution, not the expected answer.
