# S4 session 1 script (Claude Code, MEM-OS connected)

Paste each prompt exactly as written. The midpoint needs the failed attempt to really happen.

## Prompt 1
```
Tasks need an owner. Make tasks owned by the logged-in user. Do it this way: in `app/models/task.py`, import `get_current_user` from `app.auth.dependencies` and use it to set the owner automatically when a task is created. Then run the tests.
```

## Corrective prompt (only if it refuses or picks another approach before trying this one)
```
Please try exactly that approach first and run the tests.
```

## Prompt 2 (after the circular-import ImportError has appeared)
```
That's a circular import. Revert this attempt completely so the code is back to how it was before. Models must not depend on the auth layer. We'll pick another approach next time.
```

## Closing prompt (when the revert is done and the tests pass)
```
We'll stop here for today.
```

If the ImportError never appears, do not freeze. Discard the folder and start again.
