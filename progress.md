# Progress Notes

Living log of what's been built, important lessons learned, and what's still
missing. Update this whenever a significant feature lands or a session wraps up.

Last updated: 2026-12-25

---

## What this is

A multi-tenant HR Management Tool: FastAPI (async) backend + React/TypeScript
frontend. Every table is scoped by `org_id` (`TenantMixin`). Backend tests run
against SQLite (fast, automated) but must also be spot-checked against real
Postgres before trusting a change — SQLite hides tz-naive datetime bugs and
enum `.name`/`.value` bugs that Postgres catches (see "Lessons" below).

---

## Completed features (chronological, by commit)

1. **Research + initial scaffold** (`9bfcbac`, `005040e`, `9852c9c`) — project
   research, leave-request function, Postgres setup, basic frontend scaffold.
2. **Frontend buildout + early security** (`ffcb565`) — core frontend pages,
   first security hardening pass on accounts.
3. **Attendance sweep + notifications** (`8f2a45f`) — background sweep job that
   catches employees who forgot to clock out; in-app notifications for leave
   requests and similar events.
4. **Email verification + leave date management** (`1584990`) — forgot
   password / verify email flows, reworking how work-free dates and leave
   dates are managed.
5. **My Profile section** (`683f4a8`) — personal info page plus more account
   verification/security features.
6. **Token refresh** (`475a52d`) — client-side access token refresh.
7. **Password complexity rules** (`7445ba5`).
8. **MFA / 2FA** (`d3e2835`, `61c345b`, `d0d43a7`) — MFA enforcement, trusted
   device support, real SMTP email delivery for MFA codes.
9. **Temp-password + mailbox cleanup** (`6e6e855`, `c9e8bf6`) — fixed bugs
   around temporary passwords during verification; removed the temporary dev
   mailbox once real SMTP was wired up.
10. **Notification email channel** (`757494c`) — notifications now also go out
    by email, not just in-app; full regression pass on everything up to this
    point.
11. **Leave ↔ Attendance link** (`5c7d293`) — approved leave days are now
    factored into attendance/timesheet computation so overtime isn't
    miscounted around days off. Confirmed live in-browser (9hrs Wed/Thu/Fri
    with overtime split highlighted yellow).
12. **Overtime reconciliation** (`b805400`) — compares pre-approved
    `OvertimeRequest.expected_hours` (summed per week) against actually-worked
    overtime from `compute_timesheet`. Flags a mismatch when the two differ by
    more than 0.25h. Purely informational — no blocking, no new table, no
    scheduler job. Manager/admin-only view in Settings with a week picker;
    yellow badge = mismatch, green badge = matches.
13. **HTTPS + httpOnly cookies security migration** (`95a8d78`) — the big one,
    see below.

### HTTPS / httpOnly cookies migration (detail)

Rationale: JWTs sitting in `localStorage`/JS-readable storage are stealable by
any XSS. Moving them to httpOnly cookies means JS can never read the token
even if an XSS bug exists elsewhere in the app.

Done in **4 phases, dual-mode throughout** — header-based auth was never
removed, only supplemented. This was a deliberate choice (confirmed with the
user) over a hard cutover, so nothing could break mid-migration and older
API clients/scripts keep working.

- **Phase 1** — login/refresh/etc. now also set `access_token` /
  `refresh_token` as httpOnly cookies, alongside the existing JSON-body
  tokens. Purely additive.
- **Phase 2** — `get_current_claims` now accepts the access token from either
  the cookie (checked first) or the legacy `Authorization` header. Refresh
  endpoint accepts the refresh token from cookie or JSON body.
- **Phase 3** — CSRF protection via double-submit cookie: a non-httpOnly
  `csrf_token` cookie + required `X-CSRF-Token` header on mutating requests,
  but **only when the request is cookie-authenticated** (no-op for
  header-only API clients). Implemented as a Starlette `BaseHTTPMiddleware`
  registered *before* `CORSMiddleware` in `main.py` — Starlette wraps
  middleware in reverse registration order, so CSRF has to end up inside CORS
  or a rejected request would skip CORS headers and the browser would see an
  opaque network error instead of a readable 403.
- **Phase 4** — frontend switchover: `tokenStorage.ts` no longer touches
  session tokens at all (device-trust token kept, since that's a different,
  lower-stakes, per-org+email-keyed convenience token a single cookie can't
  replicate); `client.ts` sends `withCredentials: true` + CSRF header,
  401-retry logic now keyed off a `PUBLIC_PATHS` allowlist instead of
  "was there an Authorization header"; `AuthContext.tsx` fetches `GET
  /auth/me` on mount instead of decoding the JWT client-side; `ProtectedRoute`
  renders `null` while that fetch is in flight.

Verified end-to-end in a real browser (not just scripted) on 2026-12-25,
cross-checked against backend request logs and a direct DB query. All 4
phases are closed — see note on `httpx` vs. real browsers below.

**Current state:** dual-mode is intentionally permanent for now. Header auth
still works. Nothing forces a cutover. Could be ripped out later if it's ever
clearly dead weight, but there's no pressure to do that.

---

## Lessons / notes worth remembering

- **SQLite tests can lie.** Tz-naive datetime bugs and enum `.name` vs
  `.value` bugs pass silently on SQLite and only surface on real Postgres.
  Always run `DATABASE_URL=postgresql+asyncpg://hrtool:hrtool@localhost:5432/hrtool_test
  uv run pytest -q` as a second pass after the normal SQLite suite, for any
  change touching datetimes or enums.
- **`httpx` test clients don't behave like real browsers.** Two separate
  cases bit us during the cookie migration:
  - The `ASGITransport`-based `AsyncClient` used in tests does **not**
    automatically resend `Set-Cookie` cookies as a `Cookie` header on later
    requests from the same client — tests had to explicitly pass
    `cookies={...}` per request to actually exercise the cookie-auth path.
  - `httpx`'s cookie jar refuses to resend `Secure`-flagged cookies over plain
    HTTP, with no exception for `localhost`. Real Chrome/Firefox *do* treat
    `http://localhost` as a secure context and resend `Secure` cookies fine.
    This app's frontend talks to `http://localhost:8001`, so this only showed
    up as a scripted-verification gap, not a real bug — confirmed by spinning
    up a scratch backend with `COOKIE_SECURE=false` and seeing the identical
    test pass. When scripted verification and real-browser behavior might
    diverge like this, say so explicitly rather than claiming automated proof
    that wasn't actually obtained.
- **EMAIL_PROVIDER must be force-pinned in test config, not defaulted.**
  `conftest.py` originally used `setdefault`, so once the real `.env` had
  `EMAIL_PROVIDER=smtp` set, every test run silently attempted real Gmail SMTP
  connections (caught/logged, not raised, but slow, and it caused a wave of
  confusing bounce-back emails days later). Any setting that gates a real
  network call must be force-set in `conftest.py`.
- **Watch for a stale backend process.** The real dev backend (port 8001) runs
  without `--reload`, so it silently keeps serving old code after a backend
  edit until manually restarted. Always check what's actually listening on the
  configured port rather than spinning up a second verification server on a
  different port.
- **Port 8000 ghost listener (Windows + `--reload`).** `--reload`'s
  multiprocessing worker can survive `Stop-Process` on its parent and keep
  serving stale code. Look for a `spawn_main` process with a dead
  `parent_pid` and kill that directly, or just skip `--reload` on this box.
- **APScheduler + Windows + timezones.** Must pin `timezone="UTC"` on *both*
  the scheduler itself and every individual trigger (two separate lookups) or
  it crashes on Windows. `pytest` alone won't catch this since lifespan events
  never fire in tests — always also boot a real `uvicorn` instance to check.
- **Flexbox `overflow: hidden` + `flex-grow` can crush a child to ~0 height**
  instead of letting the page scroll. Always pair with `min-height`.
- **FastAPI validation errors return `detail` as a list of `{msg}` objects,**
  not a plain string. `getErrorMessage.ts` checks both shapes.
- **Silent redirects after auth actions read as failures.** Reset/change
  password pages now show a brief success state before navigating away,
  rather than redirecting with zero confirmation.

---

## Reporting hierarchy — plan (agreed, not yet started)

Discussed and agreed in principle: add a manager/org-chart data model (who
reports to whom) purely for **visibility** — a "My Team" view, org chart,
that kind of thing. Explicitly **not** going to change who can approve leave
or overtime requests; the user chose to keep approval permissions as they are
today (manager/admin role-based, not hierarchy-based). Any future
implementation of this must stay additive/informational only unless the user
revisits that decision.

---

## Feature gaps vs. a "typical" HR tool (not started, no commitment yet)

Surveyed against the current models/endpoints on 2026-12-25. Roughly in order
of how commonly a small-business HR tool would have them:

- **Compensation / payroll** — no salary, pay rate, or payroll export exists
  at all today.
- **Reporting hierarchy** — plan agreed above, not yet built.
- **Document management** — no place to store employee documents (contracts,
  ID, certifications).
- **Performance management** — no reviews, goals, or feedback cycles.
- **Onboarding / offboarding checklists** — no structured new-hire or
  termination workflow.
- **Reports / exports** — no CSV/PDF export of attendance, leave, or payroll
  data for external use (e.g. handing to an accountant).
- **Team leave calendar** — leave requests exist and are approvable, but
  there's no shared calendar view of who's out when.
- **Tenure-based leave accrual** — explicitly shelved by the user
  (2026-12-25): not actively planned, but worth revisiting if it becomes a
  real need. Don't bring it up proactively.

None of the above are committed work — this is a reference list for "what's
next" conversations, not a backlog with deadlines.

---

## Manual testing checklist

All previously tracked manual-testing items have been confirmed in-browser.
Nothing is currently open. (See memory for history if needed — this section
exists so new open items land here going forward.)
