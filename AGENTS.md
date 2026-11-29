# AGENTS.md

Instructions for AI coding agents working in this repository. Read this file before changing code. For setup, architecture, and design detail, read README.md. 

## Project

LocalWiFi-Sync is a mesh of computers on one local Wi-Fi or hotspot network. Nodes sync a shared folder over TCP, resolve conflicts by version, and report to a FastAPI backend backed by PostgreSQL. Nodes stay on one local network. Do not add internet-facing behavior, Bluetooth transport, or features outside the design in README.md without asking.

## Layout

- `backend/`: FastAPI app, SQLAlchemy models, routes, security code
- `sync/`: sync node (discovery, manifests, transfer, conflict logic)
- `frontend/`: Vue 3 app (not started; do not create it unless asked)
- `docs/`: notes and test results

## Commands

- Install backend dependencies: `pip install -r backend/requirements.txt`
- Run backend: `uvicorn backend.main:app --host 0.0.0.0 --port 8000`
- Health check: `curl http://127.0.0.1:8000/api/v1/health`

If a command in this list does not work because the code does not exist yet, say so instead of inventing files to make it run.

## Security rules

- Never commit `.env`, and never print, log, or hard-code secrets, keys, or passwords. Read them from environment variables through python-dotenv.
- Keep `.env.example` in sync with every variable the code reads, with placeholder values only.
- Build SQL only through SQLAlchemy. Never concatenate strings into SQL.
- Hash passwords with bcrypt. Encrypt sensitive profile fields with Fernet.
- Set the JWT in an httponly cookie with `samesite="strict"` and `secure=COOKIE_SECURE`. Never store tokens in localStorage.
- Sign JWTs with HS256 and keep expiry at 15 to 30 minutes.
- Check the caller's role from the membership row on every network request. Never trust a role claimed in the token.
- Store only the SHA-256 hash of invite tokens. Invite tokens expire after 24 hours and work once.
- Return 401 when no valid token is present, and 403 when the caller is authenticated but lacks membership or the required role.

## Network rules

- The server binds to `0.0.0.0` only where other LAN machines must connect. The database listens on `127.0.0.1` only.
- Use the `SERVER_IP` variable for the health endpoint's IP. Do not use `gethostbyname()`, which returns `127.0.1.1` on Ubuntu.
- Sync uses TCP on port 9000. Discovery uses UDP broadcast on a fixed port defined in one constant.
- Received files go to a temporary name and are renamed only after the SHA-256 hash matches.

## Sync and conflict rules

- Every edit carries its base version, its new version number, and its node ID.
- A conflict is an incoming edit whose base version does not match the local version.
- The winner is the higher version number, with ties broken by node ID. Never use timestamps to pick a winner.
- The losing copy is named `<file>.conflict-<node-id>-<short-hash>`. Build the name from edit data, not the local clock.
- Before creating a conflict copy, check for an existing file with the same hash.
- Only admins resolve conflicts. A resolution is a new ordinary edit with a higher version number, not a direct file write.
- Track handled change IDs so changes do not loop.

## API rules

- Routes live under `/api/v1/`.
- Validate input with Pydantic models.
- Return 400 for validation errors. Override FastAPI's default 422 with an exception handler.
- Use one consistent JSON response format for success and errors.

## Code style

- Python 3.12. Use type hints on public functions.
- Keep the socket programs on the standard library `socket` module.
- Prefer small functions and explicit names. Put configuration in one module that reads `.env`.
- Do not add dependencies without listing them in `backend/requirements.txt` and explaining why in the commit message.

## Testing

- Test sync behavior with at least two processes on one machine, using `127.0.0.1` and separate ports, before testing across machines.
- Test the conflict rule with two edits from the same base version and confirm every node picks the same winner.
- Test auth routes for 401 and 403 in addition to the success path.
- Report exactly which tests ran and their results. Do not claim tests passed if they did not run.

## Git

- Make small commits with clear messages, one logical change per commit.
- Never force-push to the shared branch.
- Do not commit generated files, virtual environments, or `node_modules`. `.gitignore` covers these.
- When a part of the design is finished, update the Status section of README.md in the same commit.

## Scope

- Do the task asked. Do not refactor unrelated code or add features the task does not mention.
- If a requirement is ambiguous, state the assumption in the reply or ask before writing large amounts of code.
