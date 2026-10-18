# Reference solutions (tooling validation only)

These files are **never copied into a run** and never shown to Claude Code or Cursor.
They exist so `eval/tests` can prove that every midpoint check and every hidden acceptance test
is passable, and that each one fails before the work is done:

- `<sid>/midpoint/`: files layered on the scenario's start state to reach the fixed midpoint.
- `<sid>/final/`: files layered on top of that to complete the continuation task.

They are one possible solution, not the expected answer. An assistant's solution is judged only by
the hidden acceptance tests and the rubric.
