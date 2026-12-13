# API contract

Base path: `/api/v1`. All bodies are JSON unless noted. Times are ISO 8601 in UTC.

This document is the contract. Update it in the same commit as any change to a route.

## Conventions

### Success responses

Successful responses return the resource or result directly, with no wrapper object.

### Error responses

Every error uses this shape:

```json
{
  "error": "validation_error",
  "message": "email must be a valid address"
}
```

`error` is a stable machine-readable code. `message` is a short human-readable sentence. Validation errors return `400` (not FastAPI's default `422`) and include a `fields` object that maps each field name to its problem:

```json
{
  "error": "validation_error",
  "message": "request body is invalid",
  "fields": {"email": "not a valid address"}
}
```

### Status codes

| Code | Meaning |
|---|---|
| 200 | Success |
| 201 | Resource created |
| 400 | Invalid input |
| 401 | No valid token, or token expired |
| 403 | Authenticated, but not a member of the network or not the required role |
| 404 | Resource not found |
| 500 | Unexpected server error |

### Authentication

Login sets an httponly cookie named `token` containing a JWT (HS256, 15 to 30 minute expiry). The cookie is set with `samesite=strict` and `secure` taken from `COOKIE_SECURE`. Protected routes read the cookie and return `401` if it is missing, invalid, or expired.

Network routes also check the caller's membership in the requested network on every request. Membership with role `user` cannot call admin routes.

Auth error codes: `not_authenticated` (cookie missing or token invalid), `token_expired` (token past its expiry), `not_a_member` (authenticated, no membership in the network), `admin_required` (member with role `user` on an admin route). A network the caller does not belong to returns `403`, the same as a network that does not exist, so network IDs cannot be probed.

## Health and identity

### GET /health

Returns the server's identity and database status. No authentication.

Response `200`:

```json
{
  "hostname": "alice-laptop",
  "ip": "192.168.1.20",
  "database": true
}
```

`ip` comes from the `SERVER_IP` variable. `database` is `false` if the database cannot be reached.

### GET /whoami

Returns where the request came from. No authentication.

Response `200`:

```json
{
  "client_ip": "127.0.0.1",
  "server_ip": "192.168.1.20",
  "origin": "local"
}
```

`client_ip` is `request.client.host`. `origin` is `local` when the client IP is `127.0.0.1` or equal to `server_ip`, and `remote` otherwise.

## Accounts

### POST /auth/register

Creates an account. No authentication.

Request:

```json
{
  "name": "Alice Rahman",
  "email": "alice@example.com",
  "password": "at-least-12-chars",
  "phone": "+15551234567"
}
```

Rules: `name` is required, trimmed, and 1–100 characters. `email` must be a valid address and unique. `password` must be at least 12 characters. `phone` is optional and is encrypted at rest.

Response `201`:

```json
{
  "id": 1,
  "name": "Alice Rahman",
  "email": "alice@example.com",
  "created_at": "2026-11-29T10:00:00Z",
  "memberships": []
}
```

Errors: `400` for invalid input, `400` with `error: "email_taken"` if the email exists.

### POST /auth/login

Logs in and sets the `token` cookie. No authentication.

Request:

```json
{
  "email": "alice@example.com",
  "password": "at-least-12-chars"
}
```

Response `200`: the same user object as `/auth/me`, with the cookie set.

Errors: `401` with `error: "invalid_credentials"` for a wrong email or password. The message is the same in both cases.

### POST /auth/logout

Clears the `token` cookie. Requires a valid token.

Response `200`:

```json
{
  "message": "logged out"
}
```

### GET /auth/me

Returns the current user. Requires a valid token.

Response `200`:

```json
{
  "id": 1,
  "name": "Alice Rahman",
  "email": "alice@example.com",
  "created_at": "2026-11-29T10:00:00Z",
  "memberships": [
    { "network_id": 1, "role": "admin" }
  ]
}
```

Roles are per network, so this response does not include a role at the top level. `memberships` lists the caller's networks and roles; `GET /networks` returns the network names and counts.

### POST /auth/change-password

Changes the password. Requires a valid token.

Request:

```json
{
  "current_password": "at-least-12-chars",
  "new_password": "another-12-chars"
}
```

Response `200`:

```json
{
  "message": "password changed"
}
```

Errors: `400` if `new_password` is too short, `401` with `error: "invalid_credentials"` if `current_password` is wrong.

## Networks

### GET /networks

Lists the networks the caller belongs to. Requires a valid token.

Response `200`, ordered by network id:

```json
[
  {
    "id": 1,
    "name": "Home lab",
    "description": "Mesh for the lab laptops",
    "folder": "/home/alice/SyncShare",
    "visible": true,
    "role": "admin",
    "created_at": "2026-11-29T10:00:00Z",
    "member_count": 5,
    "open_conflicts": 1
  }
]
```

Rules: `role` is the caller's membership role. `member_count` counts members of the network. `open_conflicts` counts conflicts with `status = "open"`. The response contains only the caller's memberships, and is `200` with `[]` when the caller has none. No token returns `401`.

### GET /networks/discover

Lists visible networks the caller is not a member of, so they can request to join. Requires a valid token. Ordered by network id.

Response `200`:

```json
[
  {
    "id": 1,
    "name": "Home lab",
    "description": "Mesh for the lab laptops",
    "folder_name": "SyncShare",
    "member_count": 5,
    "requested": false
  }
]
```

`folder_name` is the last segment of the network folder; joining users must pick a folder with the same name. `requested` is `true` while the caller has a pending join request. Networks with `visible: false` never appear.

### GET /networks/{network_id}

Returns one network's details for a member. Requires a valid token.

Response `200`:

```json
{
  "id": 1,
  "name": "Home lab",
  "description": "Mesh for the lab laptops",
  "folder": "/home/alice/SyncShare",
  "visible": true,
  "role": "admin",
  "created_at": "2026-11-29T10:00:00Z",
  "member_count": 5,
  "open_conflicts": 1
}
```

Rules: `role` is the caller's membership role. Non-members and unknown network ids both return `403` (`not_a_member`), so the endpoint does not reveal which networks exist. No token returns `401`.

### PATCH /networks/{network_id}

Edits a network's details. Requires a valid token and the `admin` role in that network.

Request (all fields optional; send only what changes):

```json
{
  "name": "Home lab",
  "description": "Mesh for the lab laptops",
  "visible": true
}
```

Rules: `name` is 1–100 characters and cannot be null. `description` is max 500; an explicit `null` or a blank string clears it. `visible` cannot be null. `folder` is not editable. An empty body returns `400` with `error: "nothing_to_update"`.

Response `200` is the same shape as `GET /networks/{network_id}`.

### GET /networks/{network_id}/members

Lists the members of a network. Requires a valid token and membership of that network.

Response `200`, admins first, then by joined date:

```json
[
  {
    "user_id": 1,
    "name": "Alice Rahman",
    "role": "admin",
    "joined_at": "2026-11-29T10:00:00Z",
    "email": "alice@example.com"
  },
  {
    "user_id": 2,
    "name": "Bob Chen",
    "role": "user",
    "joined_at": "2026-12-02T10:00:00Z",
    "email": null
  }
]
```

Rules: `email` is returned only when the caller is an admin of the network (`null` otherwise). Non-members and unknown network ids return `403` (`not_a_member`). No token returns `401`.

### DELETE /networks/{network_id}/members/{user_id}

Removes a member from a network. Requires a valid token and the `admin` role in that network.

Response `200`:

```json
{ "user_id": 2, "removed": true }
```

Rules: an admin cannot remove themselves (`400`, `cannot_remove_self`), which keeps at least one admin in the network. An unknown member id returns `404` (`not_found`). The removed user loses access to the network immediately; their files and sync history are untouched. Non-admins get `403`.

### GET /networks/{network_id}/activity

Returns the latest activity for a network, newest first (at most 50 rows). Requires a valid token and membership of that network.

Response `200`:

```json
[
  {
    "id": 12,
    "kind": "member_removed",
    "actor_name": "Alice Rahman",
    "subject_name": "Bob Chen",
    "detail": null,
    "created_at": "2026-12-12T09:30:00Z"
  }
]
```

Rules: `kind` is one of `network_created`, `network_updated`, `invite_created`, `join_requested`, `request_approved`, `request_denied`, `member_joined`, `member_removed`, `conflict_resolved`. `actor_name`/`subject_name` are resolved user names (`null` when absent); `detail` carries a file path for conflict events. Non-members and unknown network ids return `403` (`not_a_member`). No token returns `401`.

### POST /networks

Creates a network. The caller becomes its admin. Requires a valid token.

Request:

```json
{
  "name": "Home lab",
  "description": "Mesh for the lab laptops",
  "folder": "/home/alice/SyncShare",
  "visible": true
}
```

Rules: `name` is 1–100 characters. `description` is optional (max 500). `folder` is required: the creator's folder where sync starts. `visible` defaults to `true`; when `false`, the network is hidden from discovery and people can only join with an invite.

Response `201`:

```json
{
  "id": 1,
  "name": "Home lab",
  "description": "Mesh for the lab laptops",
  "folder": "/home/alice/SyncShare",
  "visible": true,
  "role": "admin"
}
```

### POST /networks/join

Joins a network with an invite token. Requires a valid token. Works for hidden and visible networks.

Request:

```json
{
  "token": "the-invite-token",
  "folder": "/home/bob/SyncShare"
}
```

The folder's last segment must match the network folder's last segment (case-sensitive, `/` and `\` both accepted), otherwise the join is rejected and the invite stays usable.

Response `200`:

```json
{
  "network_id": 1,
  "role": "user"
}
```

Errors: `400` with `error: "invite_invalid"` if the token is unknown, expired, or already used. `400` with `error: "already_member"` if the caller already belongs to the network. `400` with `error: "folder_mismatch"` if the folder name differs.

### POST /networks/{network_id}/join-requests

Requests to join a visible network. Requires a valid token.

Request:

```json
{
  "folder": "/home/bob/SyncShare"
}
```

Response `200`:

```json
{
  "network_id": 1,
  "status": "pending"
}
```

An admin of the network approves or denies the request. Errors: `404` if the network does not exist; `400` with `error: "already_member"`, `"network_not_visible"`, `"request_pending"`, or `"folder_mismatch"`. A denied request can be sent again with a new folder.

## Admin routes

These routes are scoped to one network. The caller must be a member with role `admin` of `network_id`. A member with role `user` gets `403`. A caller with no membership gets `403`. No token gets `401`.

### POST /networks/{network_id}/admin/invites

Creates a single-use invite token for the network. The token is returned once. Only its SHA-256 hash is stored, and it expires after 24 hours.

Response `201`:

```json
{
  "token": "the-invite-token",
  "expires_at": "2026-11-30T10:00:00Z"
}
```

### GET /networks/{network_id}/admin/requests

Lists pending join requests. Ordered by creation time.

Response `200`:

```json
[
  {
    "id": 7,
    "user_id": 2,
    "user_name": "Joe",
    "user_email": "joe@example.com",
    "folder": "/home/joe/SyncShare",
    "created_at": "2026-11-29T10:02:00Z"
  }
]
```

### POST /networks/{network_id}/admin/requests/{id}

Approves or denies a pending join request. Approving adds the requester as a member with role `user`; if they already joined by invite, their membership is kept.

Request:

```json
{
  "approve": true
}
```

Response `200`:

```json
{
  "id": 7,
  "status": "approved"
}
```

`status` is `approved` or `denied`. Errors: `404` if the request is not in this network; `400` with `error: "already_decided"` if it was already handled.

### GET /networks/{network_id}/admin/conflicts

Lists open conflicts in the network.

Response `200`:

```json
[
  {
    "id": 7,
    "file_path": "notes.txt",
    "main": {"node_id": "bob-laptop", "hash": "3a7bd3e2..."},
    "other": {"node_id": "alice-pc", "hash": "9f86d081..."},
    "base_version": 4,
    "created_at": "2026-11-29T10:05:00Z"
  }
]
```

`hash` values are shown as full SHA-256 hex digests in responses. The examples above are shortened for readability.

### POST /networks/{network_id}/admin/conflicts/{id}/resolve

Resolves an open conflict. The server creates a new version of the file with the chosen content and sends it to the nodes as an ordinary edit.

Request:

```json
{
  "keep": "main"
}
```

`keep` must be `main` or `other`.

Response `200`:

```json
{
  "id": 7,
  "status": "resolved",
  "file_path": "notes.txt",
  "new_version": 6
}
```

`new_version` is the file's current version plus one. In the example above, both edits started from version 4 and produced version 5, so the admin's resolution is version 6.

Errors: `400` with `error: "invalid_choice"` if `keep` is not `main` or `other`. `404` if the conflict does not exist in this network. `400` with `error: "already_resolved"` if the conflict is closed.

## Node routes

Routes that sync nodes call. They are not user routes: instead of the JWT cookie they require the shared node key in the `X-Node-Key` header, which must equal the backend's `NODE_KEY`. A missing or wrong key returns `401` (`not_authenticated`), and so does a backend with no `NODE_KEY` configured.

### PUT /networks/{network_id}/nodes/{node_id}

Heartbeat: registers or refreshes a sync node.

Request:

```json
{ "hostname": "alice-laptop", "ip": "192.168.1.21" }
```

`ip` is optional; without it the backend uses the caller's address. Response `200`:

```json
{ "node_id": "alice-pc", "hostname": "alice-laptop", "ip": "192.168.1.21", "last_seen": "2026-12-13T10:00:00Z" }
```

`404` if the network does not exist.

### POST /networks/{network_id}/changes

Reports one sync change. Idempotent by `change_id`.

Request:

```json
{
  "change_id": "5f0c2d1e-8a3b-4e7f-9c21-0d6b7a2f9e10",
  "path": "notes.txt",
  "base_version": 4,
  "new_version": 5,
  "node_id": "alice-pc",
  "hash": "9f86d081...",
  "deleted": false
}
```

Response `200`:

```json
{
  "change_id": "5f0c2d1e-8a3b-4e7f-9c21-0d6b7a2f9e10",
  "path": "notes.txt",
  "base_version": 4,
  "new_version": 5,
  "node_id": "alice-pc",
  "hash": "9f86d081...",
  "deleted": false,
  "created_at": "2026-12-13T10:00:00Z"
}
```

Rules: repeating a `change_id` returns the stored row and changes nothing. The backend orders changes per path by version, then node ID. A winning tombstone (`hash: ""`, `deleted: true`) removes the `files` row. Its history remains available to prevent older reports from restoring the row. `404` for an unknown network, `400` (`change_in_other_network`) if the id already belongs to another network.

### GET /networks/{network_id}/changes

Lists changes for a node to apply, oldest first (max 500).

Query: `since` (optional ISO timestamp) returns changes with `created_at >= since`. To continue after a row, send both its exact `created_at` as `since` and its `change_id` as `after_id`. The server then returns rows strictly after that pair, ordered by timestamp and ID. An `after_id` without `since` returns `400`.

Each row has the same shape as the `POST` response, so `deleted` is always present. Preserve any fractional seconds in `created_at` when using it as a cursor.

### POST /networks/{network_id}/conflicts

Reports a conflict a node detected, so an admin can resolve it in the web app.

Request:

```json
{
  "path": "notes.txt",
  "base_version": 4,
  "main_node_id": "bob-laptop",
  "main_hash": "3a7bd3e2...",
  "other_node_id": "alice-pc",
  "other_hash": "9f86d081..."
}
```

`main` is the winning side (higher version, then node id) and `other` the losing side, so every node reports the same labels. Response `200` is the conflict object from `GET /networks/{network_id}/admin/conflicts`. While a conflict with the same path and both hashes is open, repeated reports return the same row instead of creating duplicates. `404` for an unknown network.

## Records

Form records owned by the caller. The `phone` field is encrypted at rest with Fernet and returned decrypted. A record that belongs to another user returns `404`. All routes require a valid token.

Record object:

```json
{
  "id": 1,
  "title": "Form 1",
  "phone": "03001234567",
  "description": "Notes from the lab",
  "created_at": "2026-11-29T10:00:00Z"
}
```

| Method | Path | Body | Response |
|---|---|---|---|
| POST | `/records` | `title` (1 to 200 chars), `phone` (optional, 7 to 15 digits, optional leading `+`), `description` (optional, up to 1,000 chars) | `201` record |
| GET | `/records` | none | `200` list of the caller's records |
| GET | `/records/{id}` | none | `200` record, or `404` |
| PUT | `/records/{id}` | same as POST, replaces the record | `200` record, or `404` |
| DELETE | `/records/{id}` | none | `200` `{"message": "record deleted"}`, or `404` |

Omitting `description` or sending `null` stores no description. On a PUT, this clears any previous description.

## Empty and error responses

These rules decide which screen the client shows.

- List routes (`GET /records`, `GET /networks/discover`, and `GET /networks/{network_id}/admin/conflicts`) return `200` with `[]` when there is nothing to show. They never return `404`, so an empty list is the empty state.
- `401` sends the user to the login page. `403` shows the forbidden page. `404` means the requested id does not exist in the caller's scope.
- A `400` response carries `error` and `message`, and validation errors also carry `fields`. Show each field's message under its input.
- A `500` response, a dropped connection, or a rejected `fetch` is the error state, with a retry button. The body of a `500` response never includes internal details.
- While a request is in flight, show the loading state. Do not treat a slow response as an error until the request fails.

## Not in this contract

The following are not yet defined and should be added here before anyone builds them: the file listing for the web app and the sync log.
