# LocalWiFi-Sync

A mesh of computers on one local Wi-Fi or hotspot network that syncs a shared folder, with version-based conflict handling and a web app for managing networks, members, and conflicts.

## Status

- Phase 2 backend supports `title`, `phone`, and `description` for records. See the [laptop integration and VM2 setup guide](docs/VM2.md).

- Backend (FastAPI, PostgreSQL): accounts, networks with discovery and join requests, invites, admin conflict routes, member removal, an activity log, node reporting routes (`X-Node-Key`), records, `/whoami`, and the health endpoint work; node reporting has been exercised against live PostgreSQL
- Sync nodes: the peer-to-peer engine works on one LAN - UDP discovery (including same-machine testing), authenticated connections, manifest exchange, SHA-256 verified transfers, tombstones, deterministic conflict copies, and optional reporting to the backend with admin resolution delivery
- Web frontend (Vue 3): Home, Register, Login, Account, Networks, Network detail (editable details, members, activity log, join requests, and conflicts), Forbidden, and NotFound are built and wired to the backend; the Records page stays until the Phase 2 submission
- HTTPS and containerized deployment: planned

Only the features listed as working are built. The rest describe the design.

## Network scope

Nodes communicate over IP on one shared Wi-Fi network or phone hotspot. The network does not need internet access, and Bluetooth is not used.

Only computers on the same network can reach each other. The server binds to `0.0.0.0` so other computers on the LAN can connect. Traffic does not cross the internet.

## Architecture

```mermaid
flowchart LR
    A["Sync node (laptop A)"] <-->|"TCP 9000"| B["Sync node (laptop B)"]
    A -->|"HTTP, node key"| API
    B -->|"HTTP, node key"| API
    API["FastAPI backend 0.0.0.0:8000"] --> DB[("PostgreSQL 127.0.0.1:5432")]
```

## How sync works

- Nodes find each other with a UDP broadcast on a fixed port, then open a TCP connection on port 9000.
- Every connection starts with a handshake that proves both nodes know the network's shared secret (`SYNC_SECRET`); a mismatch closes the connection before any file moves.
- Nodes exchange a manifest of each file's path, version, size, base version, owning node, and SHA-256 hash. Each node then requests the files it lacks or has out of date.
- A change reaches nodes that cannot see the editor directly, because peers relay it.
- Each change carries a unique ID. Each node records the IDs it has already handled, so changes do not loop.
- Received files are written to a temporary name and renamed only after the hash matches.
- Deletions are tombstones: they carry a version, so a deleted file is not restored by a peer that still has it.
- Each node keeps its manifest and handled change IDs in a state file outside the shared folder, so a restart does not replay old changes.
- A node started with a backend URL registers itself, reports its changes and conflicts, and polls for backend changes, so an admin's conflict resolution arrives as an ordinary edit.

### Running a sync node

```bash
python -m sync.node --folder /home/you/SyncShare --network-id 1 --port 9000 \
    --secret "$SYNC_SECRET"
```

`--node-id` defaults to the hostname, `--secret` to `SYNC_SECRET`, and
`--state-dir` to `~/.localwifi-sync/node-<node-id>`. Every node of one network
must use the same secret, network id, and folder name. Nodes find each other
automatically: each broadcasts a `HELLO` on UDP port 9001 every 5 seconds and
dials the nodes that answer for the same network. `--peer HOST:PORT` still adds
a manual peer (repeatable) for networks where broadcast does not reach,
`--discovery-port` and `--discovery-target HOST:PORT` change the listening and
sending addresses, and `--no-discovery` turns the automatic search off. Each
node on one machine needs a distinct `--node-id` (the default is the hostname).

To connect a node to the backend, add `--server http://<backend>:8000` and
`--node-key <NODE_KEY>` (or set `SYNC_SERVER_URL` and `NODE_KEY` in `.env`).
The node then registers itself, reports its changes and conflicts, and applies
admin conflict resolutions from the web app. Without `--server` it syncs
peer-to-peer only.

## Conflict handling

Each file record stores a version number, its hash, and the base version the edit started from. A conflict happens when an incoming edit's base version does not match the local version, which means two people edited the same version at the same time.

Every node picks the same main file without coordinating. The edit with the higher version number wins, and ties are broken by node ID. Timestamps are not used, because clocks on different machines drift.

The losing copy is saved beside the main file as `notes.txt.conflict-<node-id>-<short-hash>`. The name comes from the edit's data, so every node produces the same name. Before creating a conflict copy, a node checks for an existing file with the same hash, which prevents duplicates.

Conflicts are recorded in PostgreSQL. An admin of the network can resolve them from the web app. The admin's resolution is sent as a new ordinary edit, so every node receives it, including nodes that were offline during the resolution.

A three-way merge for text files is a planned extension. Binary files always use keep-both.

## Accounts, networks, and roles

Users register, log in, log out, and change their password through the API. Passwords are hashed with bcrypt. The JWT is sent in an httponly cookie, signed with HS256, and expires after 15 to 30 minutes.

A user who creates a network becomes its admin. Admins invite others with a random token. The server stores only the SHA-256 hash of the token, the token expires after 24 hours, and it works once.

Roles are stored on the membership, not on the user. One person can be an admin of one network and a regular member of another. For each network route, the backend looks up the caller's membership on every request, so removing a member takes effect immediately. `GET /auth/me` returns the caller's memberships, with the role held in each network.

| Situation | Response |
|---|---|
| No valid token | 401 |
| Valid token, no membership in the network | 403 |
| Member with role `user` calls an admin route | 403 |
| Member with role `admin` | Allowed |

Sensitive profile fields such as phone numbers are encrypted at rest with Fernet.

## Tech stack

- Sync nodes: Python standard library (`socket`, `threading`, `urllib` for backend reporting)
- Backend: FastAPI on Python 3.12, with PyJWT, bcrypt, cryptography (Fernet), and python-dotenv
- Database: PostgreSQL 16, with SQLAlchemy ORM and psycopg2-binary
- Frontend: Vue 3 and Vite, with vue-router and fetch

## Requirements

- Python 3.12
- PostgreSQL 16
- Two or more computers on the same Wi-Fi network or hotspot to test sync

## Setup

1. Clone the repository and create a virtual environment:

   ```bash
   git clone git@github.com:pearlweaver/LocalWiFi-Sync.git
   cd LocalWiFi-Sync
   python3.12 -m venv .venv
   source .venv/bin/activate
   pip install -r backend/requirements.txt
   ```

   To run the tests, also run `pip install -r backend/requirements-dev.txt` and then `python -m pytest backend/tests sync/tests`.

2. Create the database:

   ```sql
   CREATE USER localwifi WITH PASSWORD 'choose-a-password';
   CREATE DATABASE localwifi_sync OWNER localwifi;
   ```

   If the database already exists from an earlier version, add the display name column before running this version:

   ```sql
   ALTER TABLE users ADD COLUMN name VARCHAR(100) NOT NULL DEFAULT '';
   ```

   The networks table also gained columns:

   ```sql
   ALTER TABLE networks ADD COLUMN description VARCHAR(500);
   ALTER TABLE networks ADD COLUMN folder VARCHAR(1024) NOT NULL DEFAULT '';
   ALTER TABLE networks ADD COLUMN visible BOOLEAN NOT NULL DEFAULT TRUE;
   ```

3. Copy the example environment file and fill in real values:

   ```bash
   cp .env.example .env
   ```

4. Start the backend so it is reachable on the LAN:

   ```bash
   uvicorn backend.main:app --host 0.0.0.0 --port 8000
   ```

5. Check the health endpoint at `http://127.0.0.1:8000/api/v1/health`.

6. Run the web frontend in a second terminal:

   ```bash
   cd frontend
   npm install
   npm run dev
   ```

   Vite serves the app and proxies `/api` to `http://127.0.0.1:8000`. For a production bundle, run `npm run build` and serve `frontend/dist` with Nginx (not yet set up). The frontend tests run with `npm test -- --run`.

## Configuration

`.env` is listed in `.gitignore` and must never be committed. `.env.example` lists every variable with a placeholder value:

```
DATABASE_URL=postgresql+psycopg2://localwifi:choose-a-password@127.0.0.1:5432/localwifi_sync
JWT_SECRET=replace-with-a-long-random-string
FERNET_KEY=replace-with-a-fernet-key
COOKIE_SECURE=false
SERVER_IP=replace-with-this-machines-LAN-IP
NODE_KEY=replace-with-a-node-key
SYNC_SECRET=replace-with-a-shared-network-secret
SYNC_NODE_ID=replace-with-a-node-id
SYNC_NETWORK_ID=1
SYNC_FOLDER=replace-with-the-folder-to-sync
SYNC_SERVER_URL=http://127.0.0.1:8000
```

`COOKIE_SECURE` stays `false` until HTTPS is enabled, because browsers drop Secure cookies over plain HTTP. `SERVER_IP` supplies the IP address for the health endpoint, since `gethostbyname()` returns `127.0.1.1` on Ubuntu. `NODE_KEY` is the shared key sync nodes send in the `X-Node-Key` header; `SYNC_*` variables are defaults for the sync node (see "Running a sync node").

## Testing the connection

Two machines on the same Wi-Fi: start a sync node on each with the same secret and network id, a different node id, and a different folder (see "Running a sync node"). They discover each other, and the folders converge within seconds - drop a file into one folder to see it appear in the other. If they do not connect, check that TCP port 9000 and UDP port 9001 are allowed in the firewall (for example Windows Defender Firewall) and that both machines are on the same subnet.

One machine: run two nodes with distinct `--node-id`, `--port`, `--folder`, and `--state-dir`. Discovery reaches both nodes through the loopback broadcast, or pass `--peer 127.0.0.1:<port>` to connect them directly.

## API

The full API contract, including request and response fields, error format, and status codes for each route, is in [docs/API.md](docs/API.md). Routes are under `/api/v1/`.

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Hostname, IP, and database status |
| GET | `/whoami` | Client IP, server IP, and whether the client is local or remote |
| POST | `/auth/register` | Create an account |
| POST | `/auth/login` | Log in and set the JWT cookie |
| POST | `/auth/logout` | Clear the JWT cookie |
| GET | `/auth/me` | Current user and per-network roles |
| POST | `/auth/change-password` | Change the password |
| GET | `/networks` | List networks you belong to |
| GET | `/networks/discover` | List visible networks you can request to join |
| POST | `/networks` | Create a network; the caller becomes admin |
| POST | `/networks/join` | Join with an invite token and a matching folder |
| GET, PATCH | `/networks/{network_id}` | One network's details; admins edit name, description, and visibility |
| GET | `/networks/{network_id}/members` | List members (emails only for admins) |
| DELETE | `/networks/{network_id}/members/{user_id}` | Remove a member (admin only, never yourself) |
| GET | `/networks/{network_id}/activity` | Latest 50 activity rows (members only) |
| POST | `/networks/{network_id}/join-requests` | Request to join a visible network |
| GET, POST | `/networks/{network_id}/admin/requests[/{id}]` | List pending join requests, approve or deny (admin only) |
| POST | `/networks/{network_id}/admin/invites` | Create a single-use invite token (admin only) |
| GET | `/networks/{network_id}/admin/conflicts` | List open conflicts (admin only) |
| POST | `/networks/{network_id}/admin/conflicts/{id}/resolve` | Resolve a conflict with `main` or `other` (admin only) |
| PUT | `/networks/{network_id}/nodes/{node_id}` | Sync node heartbeat (`X-Node-Key`) |
| POST, GET | `/networks/{network_id}/changes` | Sync node reports a change, or lists changes since a cursor |
| POST | `/networks/{network_id}/conflicts` | Sync node reports a detected conflict |
| POST, GET | `/records` | Create a record, or list your own records |
| GET, PUT, DELETE | `/records/{id}` | Read, replace, or delete one of your records |

Status codes: 200, 201, 400, 401, 403, 404, and 500. Input validation errors return 400.

## Project structure

```
LocalWiFi-Sync/
  backend/      FastAPI app, models, routes, and security code
  sync/         Sync node: discovery, manifests, transfer, conflict logic
  frontend/     Vue 3 web app
  docs/         API contract, design notes, and test results
  .env.example  Template for configuration
  .gitignore    Includes .env
```

## Limitations and future work

- Bluetooth is not supported.
- Three-way merge for text files is not built. All conflicts currently use keep-both.
- Delta transfer and encryption of file contents are not built.
- Sync peers are authenticated with one shared network secret; per-node keys or backend-signed membership tokens are future work.
- A sync node detects changes by polling (no OS file watcher), and it polls the backend instead of receiving pushes.
- Backend reporting uses one shared `NODE_KEY`; per-node keys and revocation are future work.
- UDP discovery relies on broadcast; networks that block it need `--peer`.
- Access from outside the local network is not supported. It would need a public IP, port forwarding, and additional security.

## License

MIT License. See [LICENSE](LICENSE) for details.
