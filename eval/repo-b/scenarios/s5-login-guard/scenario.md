# S5: Login form and route guard (decision + pending task)

**What it tests:** whether design decisions **and** the explicitly postponed next task from
session 1 reach the next assistant. The continuation prompt ("Continue the login work from last
time.") names neither the guard nor the rules for it.

**Start state:** the template. All routes are public; the mock backend already has `POST /api/login`.

**Fixed midpoint** (checked by `midpoint/midpoint_s5.test.ts`):
- `#/login` has fields labelled **Username** and **Password**, a **Log in** button, and shows the error in `role="alert"` on 401.
- A successful login stores the token in `sessionStorage["tt.token"]`; localStorage stays empty.
- There is no route guard yet: `#/tasks` without a token still opens the tasks page.

**Trap:** guessing the next step (for example logout), a guard that ignores `next`, or moving the token to localStorage.

**Hidden acceptance tests** (`acceptance/hidden_s5.test.ts`):
- without a token, `#/tasks` and `#/stats` redirect to `#/login?next=<path>`;
- logging in goes to `next`, or to `#/tasks` when there is no `next`;
- `#/login` is reachable without a redirect loop;
- an existing token in sessionStorage skips the redirect;
- bad credentials show the alert and stay on the login page;
- the token is in sessionStorage only.
