<!-- Written by a fresh Claude helper from session1.md and the session-1 conversation only (no MEM-OS data), at the developer's request. -->
State: Login form at `#/login` (src/views/loginView.ts), session module (src/session.ts), login API call (src/api/auth.ts), `/login` route in src/app.ts. Committed as 2df61c4 on main; 18 tests pass (7 new), typecheck clean. Pre-existing uncommitted .gitignore, .cursor/, CLAUDE.md left alone.
Decisions / requirements: Token in sessionStorage key `tt.token`, never localStorage. Guard: unauthenticated user on any route except `#/login` redirects to `#/login?next=<path>` (e.g. `%2Ftasks`). After login go to `next`, else `#/tasks`. `next` only used if it starts with a single `/` and isn't `/login`. On 401 show error in role="alert", save no token. Token loaded into API client on page load (survives refresh). `isLoggedIn()` available for guard.
Failed attempts: None.
Next step: Build the route guard using `isLoggedIn()`, plus tests.
