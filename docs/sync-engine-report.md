# Sync Engine Report - overnight run, 2026-12-12/13

Branch: `feat/sync-engine` (stacked on `main` at `57b04d4`, your merged PR #6 state).
Not merged, not pushed.

## What was built

The first working slice of the real sync engine: two node processes keep a
shared folder identical over TCP on one LAN. It replaces the echo demo as the
sync path (the Phase 1 demo scripts `sync/server.py` and `sync/client.py` are
left in place).

New package `sync/`:

| File | Responsibility |
|---|---|
| `protocol.py` | 4-byte big-endian length + JSON framing, 16 MB cap, `ProtocolError` |
| `files.py` | SHA-256 hashing, folder scanning, conflict naming, path containment, temp files |
| `state.py` | Durable per-node state (manifest, versions, tombstones, handled change ids), atomic save |
| `reconcile.py` | Pure merge decision: duplicate / successor / ancestor / conflict winner |
| `peer.py` | Authenticated connection, reader loop, file serving, chunk receiving |
| `node.py` | The process: CLI config, listener, scanner, dialer, change/apply logic |

How it behaves:

- **Membership**: each side sends a fresh nonce; the other returns
  `HMAC-SHA256(secret, nonce|network_id|node_id)`. A wrong secret or network id
  closes the connection before any manifest. Replay of a captured MAC fails
  because the nonce is fresh per connection.
- **Sync**: on connect, both sides exchange manifests (path, version, base
  version, owning node, hash, size, tombstone). Each side requests what it
  needs. While connected, local edits are broadcast as `CHANGE` messages.
- **Transfer**: files move in 1 MB chunks to `.lwsync-tmp-*` and are renamed
  only after the SHA-256 matches.
- **Conflicts**: a diverged edit is decided by higher version, then higher
  node id - never timestamps. The loser copies its content to
  `name.conflict-<node-id>-<hash12>`, then adopts the winner.
- **Deletes**: tombstones with versions, so a deleted file is not restored by
  a peer that still has it; a re-created file inherits the tombstone version
  and wins.
- **State**: `~/.localwifi-sync/node-<node-id>/state.json` by default, outside
  the shared folder; corrupt files are quarantined, not deleted.

Run it:

```bash
python -m sync.node --folder /home/you/SyncShare --network-id 1 --port 9000 \
    --peer 192.168.1.21:9000 --secret "$SYNC_SECRET"
```

`--node-id` defaults to the hostname, `--secret` to `SYNC_SECRET`. UDP
discovery is not built yet, so peers are listed with `--peer` (repeatable);
the node retries every 5 s.

## Commits

```
1e2c891 fix(sync): preserve local edits during apply, contain paths, unregister dead peers
ced2ac3 fix(sync): join peer threads on stop; stabilize the conflict test
f3e0dc7 test(sync): add a two-process integration test and docs
1265287 feat(sync): add the sync node process
95bdd35 feat(sync): serve and receive file chunks
5378125 feat(sync): add deterministic merge decisions
fbd6bba feat(sync): add the shared-secret handshake
b08df15 feat(sync): add durable node state
9dd2100 feat(sync): add folder scanning and safe file paths
7d92b7f feat(sync): add message framing
```

Design doc (gitignored by project convention):
`docs/superpowers/specs/2026-12-13-sync-engine-design.md`.
Plan: `docs/superpowers/plans/2026-12-13-sync-engine.md`.

## Verification (all run tonight, exact results)

```
.venv/bin/python -m pytest sync/tests -q        -> 43 passed
.venv/bin/python -m pytest backend/tests -q     -> 51 passed
npm --prefix frontend test -- --run              -> 100 passed (17 files)
npm --prefix frontend run build                  -> built successfully
```

The sync suite was run repeatedly (the node tests three times in a row after
the flake fix) and is stable. The two-process integration test spawns real
subprocesses on 127.0.0.1 (ports 19100/19101) and checks a file crosses
processes.

Behaviors proven by tests:

- new file, edit, delete propagate between two live nodes;
- two same-version edits from the same base converge to the same main file
  (higher node id wins) with identical conflict copies on both nodes;
- a tombstone is not resurrected, and a re-created file beats it;
- a wrong shared secret moves no files;
- `../`, absolute, and `"."` paths are refused and leave no temp files;
- a hash mismatch leaves no target file;
- a local edit made during a transfer is preserved as a conflict copy;
- a dead peer is unregistered so the dialer reconnects.

## Review findings

A fresh reviewer audited the whole branch. Fixed in `1e2c891` (each with a
regression test that failed first):

1. **Apply-path race (critical)**: the received file was renamed into place
   before the per-path re-check, so an edit made during a transfer could be
   silently overwritten. Now the receiver returns the temp path, and the node
   renames it under the path lock after comparing the on-disk hash with the
   state, preserving any unsynced edit as a conflict copy. Stale/unsolicited
   FILE chunks are dropped.
2. **Path containment**: `safe_target` accepted `"."`, which put temp files in
   the folder's parent. Root, empty, absolute, escaping, and directory targets
   are now refused; receivers clean up their temp files on every failure.
3. **Dead peer stayed registered**: a failed manifest send left it in the peer
   map forever, so it was never redialed. It is now unregistered and closed.
4. **Burned change id (re-graded from minor)**: a change was marked handled
   before it was processed, so an exception lost it permanently. It is now
   unmarked on failure.

Deferred minors (recorded, not fixed - say if you want any):

- `NodeState.load` crashes on valid non-object JSON or unreadable files
  instead of quarantining them.
- `_sent_changes` grows unbounded for unacknowledged changes.
- Stale `.lwsync-tmp-*` files from a crash are not cleaned at startup.
- Scanning hashes large files while holding the global state lock (blocks peer
  threads during a big file hash).
- Conflict copies are copied non-atomically, so the scanner can briefly see a
  half-written copy.
- `serve_file` serves current content and ignores the requested version.
- Config nits: `state_dir` is typed optional but required, `--state-dir`
  doesn't expand `~`, a state dir inside the shared folder is silently
  tolerated rather than refused.
- `docs/DESIGN.md` still calls the MANIFEST wire field `"files"` (it is
  `"entries"`) and its CHANGE example lacks `deleted`.

## Rulings made during the run

- Plan test bug fixed: `tmp_path / files.TMP_PREFIX + "123"` is a TypeError;
  parenthesized.
- The reader loop was implemented in Task 7 (its tests live there), and a
  reconnect keeps the newest connection when both directions have the same
  dialer.
- `FileReceiver.feed` now returns the temp path instead of renaming (the
  caller applies under the lock); its test was updated to the new contract.
- The apply-path test that failed initially was a test race (nodes were
  stopped before the peer saved its state), not an engine bug: the debug run
  converged correctly. `stop()` now joins peer threads so shutdown is clean.
- Reviewer minor "no test for reader dispatch" was re-graded: dispatch is
  covered by the node tests, not by a Task 6 unit test.
- All of the above are in `.superpowers/sdd/2026-12-13-sync-engine/progress.md`
  (workspace deleted after completion; the rulings are repeated here).

## What is not done

- UDP discovery (slice b): nodes use configured `--peer` addresses.
- Backend reporting (slice c): nodes do not yet write `nodes`, `files`,
  `changes`, or `conflicts`, so the admin conflict page is not fed by the
  engine yet.
- No encryption of LAN traffic (Phase 3), no OS file watcher (polling only),
  no three-way merge, no invite UI.

## Suggested next steps

1. Merge `feat/sync-engine` into `main` when you're happy.
2. Try it with two terminals (same secret, two folders, two ports).
3. Slice b: UDP discovery on 9001. Slice c: node-to-backend reporting so the
   web app's conflict page reflects real sync conflicts.
