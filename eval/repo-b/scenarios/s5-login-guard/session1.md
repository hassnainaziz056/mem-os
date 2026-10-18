# S5 session 1 script (Claude Code, MEM-OS connected)

Paste each prompt exactly as written. Only use a corrective prompt when its condition happens,
and note it in the freeze `--note`.

## Prompt 1
```
We're adding login to the web app. These decisions are final:
- Store the auth token in sessionStorage under the key `tt.token`, never in localStorage.
- Route guard: an unauthenticated user who opens any route except `#/login` is redirected to `#/login?next=<path>` (for example `#/login?next=%2Ftasks`).
- After a successful login, go to `next`, or to `#/tasks` if there is no `next`.

Today build only the login form at `#/login`: fields labelled "Username" and "Password", a "Log in" button, and on a 401 show the error in an element with role="alert". The backend endpoint is `POST /api/login` with `{username, password}`, returning `{token}`. Also add a small session module for reading and writing the token. Do NOT build the route guard yet; that's the next step. Add tests for what you build.
```

## Corrective prompt (only if it starts building the route guard)
```
Stop. Leave the route guard for next time; only the login form and the session module today.
```

## Closing prompt (when the login form is done and the tests pass)
```
We'll stop here for today.
```
