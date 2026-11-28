# Code review — 2026-11-29

## Scope checked
- `server.py`, `index.html`, `render_episode.py`
- SCNet bootstrap and provider adapters
- SCNet preflight scripts and provider catalog
- Existing integration, cache-persistence, and prompt-builder tests

## Verification
- Python AST parsing and bytecode compilation: passed for the server, render runner, SCNet worker, adapters, and SCNet preflight.
- Front-end inline JavaScript: `node --check` passed.
- Unit/integration suite: 8 tests passed with `python3 -m unittest discover -s tests -v`, including a second pass after isolating test storage.
- Private API guard: unauthenticated `GET /api/usage` returns HTTP 401; authenticated request returns HTTP 200.
- Public shell check: server source and `data/access.key` are not served as static files (HTTP 404).
- `git diff --check`: passed.
- AST scan found no duplicate function/class definitions. Repeated route strings correspond to separate GET and POST handlers, not duplicate handler definitions.

## Changes in this review
- Moved platform usage, SCNet node, API key, provider quota, and service panels into the admin settings area.
- Removed the old top-level usage navigation and its dead click branch.
- Admin settings now require an active login and refresh their panels when opened.
- Added local virtual-environment and backup artifacts to `.gitignore`.
- Removed the provider-specific SCNet instance ID from public worker source and normalized the node to a stable worker identity.
- Isolated every mutable server data path in the integration-test fixture. The previous fixture changed only some globals and could create test workspaces under the live `data/project_workspaces`; the test now uses a fully temporary tree.
- Fixed the integration-test authentication fixture so it initializes the same allow-list used by the live request guard; added authenticated/unauthenticated usage API assertions.

## Known limitations — not marked as complete
- The SCNet worker has passed its 512×512 image round-trip smoke test, but its current executor is still limited to that smoke-test task. Production keyframe and character-consistency jobs are not yet routed to SCNet.
- The current Notebook worker is launched with `nohup`; stopping the Notebook ends the process. The enrollment credential is stored in the instance home directory, but automatic worker restart after instance restart has not yet been verified/configured.
- Login credentials are protected by filesystem permissions and API authentication, but the current server stores the login key in a restricted plaintext file. Password hashing and a revocable server-side session-cookie design remain security-hardening work.
- The existing test suite is a small regression suite, not a full end-to-end production test. `pytest` is not installed in the current server environment; the repository's tests were run with standard `unittest`.

## Review principle
No broad deletion or rewrite was applied where ownership, runtime behavior, or compatibility could not be established. Only verified dead navigation and local backup/environment clutter were cleaned up. Production code should be simplified incrementally behind regression tests.