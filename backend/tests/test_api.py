from datetime import datetime, timedelta, timezone
import jwt
from fastapi.testclient import TestClient
from sqlalchemy import select
from backend.config import JWT_SECRET
from backend.db import get_db
from backend.main import app
from backend.models import Activity, Change, Conflict, Invite, JoinRequest, Membership, Record, SyncFile, User
from backend.security import decrypt_text, hash_token
from backend.tests.conftest import PASSWORD

A = "/api/v1"


def test_health_up(make_client):
    r = make_client().get(f"{A}/health")
    assert r.status_code == 200
    body = r.json()
    assert body["ip"] == "192.168.1.20" and body["database"] is True and body["hostname"]


def test_health_db_down(make_client):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    bad = sessionmaker(bind=create_engine("sqlite:////nonexistent_dir/x.db"))

    def broken():
        s = bad()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = broken
    r = make_client().get(f"{A}/health")
    assert r.status_code == 200 and r.json()["database"] is False


def whoami_from(host: str):
    return TestClient(app, client=(host, 50000)).get(f"{A}/whoami")


def test_whoami_local_loopback():
    r = whoami_from("127.0.0.1")
    assert r.status_code == 200
    assert r.json() == {"client_ip": "127.0.0.1", "server_ip": "192.168.1.20", "origin": "local"}


def test_whoami_local_server_ip():
    r = whoami_from("192.168.1.20")
    assert r.status_code == 200
    assert r.json() == {"client_ip": "192.168.1.20", "server_ip": "192.168.1.20", "origin": "local"}


def test_whoami_remote():
    r = whoami_from("192.168.1.50")
    assert r.status_code == 200
    assert r.json() == {"client_ip": "192.168.1.50", "server_ip": "192.168.1.20", "origin": "remote"}


def test_unknown_route_format(make_client):
    r = make_client().get(f"{A}/nope")
    assert r.status_code == 404 and r.json()["error"] == "not_found"


def test_server_error_format(make_client):
    def boom():
        raise RuntimeError("x")
    app.add_api_route("/api/v1/boom", boom)
    r = make_client().get(f"{A}/boom")
    assert r.status_code == 500 and r.json() == {"error": "internal_error", "message": "unexpected server error"}


def test_validation_is_400_with_fields(make_client):
    r = make_client().post(f"{A}/auth/register", json={"name": "Test", "email": "bad", "password": "short"})
    assert r.status_code == 400
    body = r.json()
    assert body["error"] == "validation_error" and set(body["fields"]) == {"email", "password"}


def test_malformed_json_is_400(make_client):
    r = make_client().post(f"{A}/auth/login", content="{oops", headers={"content-type": "application/json"})
    assert r.status_code == 400 and r.json()["error"] == "validation_error"


def test_register_requires_name(make_client):
    r = make_client().post(f"{A}/auth/register", json={"email": "n@example.com", "password": PASSWORD})
    assert r.status_code == 400
    assert "name" in r.json()["fields"]


def test_register_name_is_trimmed_and_returned(make_client):
    c = make_client()
    r = c.post(f"{A}/auth/register", json={"name": "  Alice Rahman  ", "email": "alice@example.com", "password": PASSWORD})
    assert r.status_code == 201 and r.json()["name"] == "Alice Rahman"
    assert c.post(f"{A}/auth/login", json={"email": "alice@example.com", "password": PASSWORD}).json()["name"] == "Alice Rahman"
    assert c.get(f"{A}/auth/me").json()["name"] == "Alice Rahman"


def test_register_duplicate_and_case(make_client):
    c = make_client()
    ok = c.post(f"{A}/auth/register", json={"name": "Alice", "email": "Al@Example.com", "password": PASSWORD})
    assert ok.status_code == 201 and ok.json()["email"] == "al@example.com"
    dup = c.post(f"{A}/auth/register", json={"name": "Alice", "email": "AL@example.com", "password": PASSWORD})
    assert dup.status_code == 400 and dup.json()["error"] == "email_taken"


def test_password_hash_and_phone_encrypted(login, db):
    c = login("a@example.com", "+15551234567")
    user = db.scalar(select(User).where(User.email == "a@example.com"))
    assert user.password_hash.startswith("$2") and PASSWORD not in user.password_hash
    assert user.phone_encrypted and "5551234567" not in user.phone_encrypted
    assert decrypt_text(user.phone_encrypted) == "+15551234567"
    me = c.get(f"{A}/auth/me").json()
    assert me["name"] == "Test User" and "phone" not in me


def test_login_errors_identical(make_client, login):
    login("a@example.com")
    c = make_client()
    wrong_pw = c.post(f"{A}/auth/login", json={"email": "a@example.com", "password": "wrong-password-1"})
    no_user = c.post(f"{A}/auth/login", json={"email": "z@example.com", "password": "wrong-password-1"})
    assert wrong_pw.status_code == no_user.status_code == 401
    assert wrong_pw.json() == no_user.json()


def test_cookie_flags(make_client, login):
    login("a@example.com")
    r = make_client().post(f"{A}/auth/register", json={"name": "Bob", "email": "b@example.com", "password": PASSWORD})
    c = make_client()
    r = c.post(f"{A}/auth/login", json={"email": "b@example.com", "password": PASSWORD})
    header = r.headers["set-cookie"].lower()
    assert "token=" in header and "httponly" in header and "samesite=strict" in header and "secure" not in header
    assert "max-age=1200" in header


def test_me_and_jwt_checks(login, make_client):
    c = login("a@example.com")
    assert c.get(f"{A}/auth/me").status_code == 200
    assert make_client().get(f"{A}/auth/me").status_code == 401
    now = datetime.now(timezone.utc)
    expired = jwt.encode({"sub": "1", "exp": now - timedelta(minutes=1)}, JWT_SECRET, algorithm="HS256")
    forged = jwt.encode({"sub": "1", "exp": now + timedelta(minutes=5)}, "x" * 40, algorithm="HS256")
    nosub = jwt.encode({"exp": now + timedelta(minutes=5)}, JWT_SECRET, algorithm="HS256")
    for tok in (expired, forged, nosub, "garbage"):
        d = make_client()
        d.cookies.set("token", tok)
        assert d.get(f"{A}/auth/me").status_code == 401
    d = make_client()
    d.cookies.set("token", expired)
    assert d.get(f"{A}/auth/me").json()["error"] == "token_expired"


def test_me_includes_memberships(login):
    c = login("a@example.com")
    assert c.get(f"{A}/auth/me").json()["memberships"] == []
    c.post(f"{A}/networks", json={"name": "n", "folder": "/srv/sync"})
    c.post(f"{A}/networks", json={"name": "m", "folder": "/srv/sync"})
    assert c.get(f"{A}/auth/me").json()["memberships"] == [
        {"network_id": 1, "role": "admin"},
        {"network_id": 2, "role": "admin"},
    ]


def test_register_and_login_include_memberships(make_client, login):
    first = make_client().post(f"{A}/auth/register", json={"name": "New", "email": "new@example.com", "password": PASSWORD})
    assert first.status_code == 201 and first.json()["memberships"] == []
    c = login("a@example.com")
    c.post(f"{A}/networks", json={"name": "n", "folder": "/srv/sync"})
    relogin = make_client().post(f"{A}/auth/login", json={"email": "a@example.com", "password": PASSWORD})
    assert relogin.status_code == 200 and relogin.json()["memberships"] == [{"network_id": 1, "role": "admin"}]


def test_jwt_claims(login):
    c = login("a@example.com")
    claims = jwt.decode(c.cookies.get("token"), JWT_SECRET, algorithms=["HS256"])
    assert 15 * 60 <= claims["exp"] - claims["iat"] <= 30 * 60 and claims["sub"] == "1"
    assert jwt.get_unverified_header(c.cookies.get("token"))["alg"] == "HS256"


def test_logout(login):
    c = login("a@example.com")
    assert c.post(f"{A}/auth/logout").json() == {"message": "logged out"}
    assert c.get(f"{A}/auth/me").status_code == 401


def test_logout_requires_login(make_client):
    assert make_client().post(f"{A}/auth/logout").status_code == 401


def test_change_password(login, make_client):
    c = login("a@example.com")
    assert c.post(f"{A}/auth/change-password", json={"current_password": "nope-nope-nope", "new_password": "another-12-chars"}).status_code == 401
    assert c.post(f"{A}/auth/change-password", json={"current_password": PASSWORD, "new_password": "short"}).status_code == 400
    assert c.post(f"{A}/auth/change-password", json={"current_password": PASSWORD, "new_password": "another-12-chars"}).status_code == 200
    d = make_client()
    assert d.post(f"{A}/auth/login", json={"email": "a@example.com", "password": PASSWORD}).status_code == 401
    assert d.post(f"{A}/auth/login", json={"email": "a@example.com", "password": "another-12-chars"}).status_code == 200


def test_long_password_is_handled(make_client):
    c = make_client()
    r = c.post(f"{A}/auth/register", json={"name": "Alice", "email": "a@example.com", "password": "x" * 80})
    assert r.status_code == 400
    r = c.post(f"{A}/auth/login", json={"email": "a@example.com", "password": "x" * 80})
    assert r.status_code == 401


def test_network_create_stores_fields(login):
    c = login("a@example.com")
    r = c.post(f"{A}/networks", json={"name": "Home lab", "description": "  Lab mesh  ", "folder": "/srv/sync", "visible": False})
    assert r.status_code == 201
    assert r.json() == {"id": 1, "name": "Home lab", "description": "Lab mesh", "folder": "/srv/sync", "visible": False, "role": "admin"}
    row = c.get(f"{A}/networks").json()[0]
    assert row["description"] == "Lab mesh" and row["folder"] == "/srv/sync" and row["visible"] is False


def test_network_create_defaults_and_validation(login):
    c = login("a@example.com")
    r = c.post(f"{A}/networks", json={"name": "Home lab", "folder": "/srv/sync"})
    assert r.status_code == 201
    assert r.json()["description"] is None and r.json()["visible"] is True
    missing = c.post(f"{A}/networks", json={"name": "No folder"})
    assert missing.status_code == 400 and "folder" in missing.json()["fields"]
    assert c.post(f"{A}/networks", json={"name": "Blank", "folder": "   "}).status_code == 400
    blank_desc = c.post(f"{A}/networks", json={"name": "X", "folder": "/srv/sync", "description": "   "})
    assert blank_desc.json()["description"] is None


def test_network_create_and_admin_matrix(login, make_client, db):
    admin = login("admin@example.com")
    other = login("other@example.com")
    net = admin.post(f"{A}/networks", json={"name": "Home lab", "folder": "/srv/sync"})
    assert net.status_code == 201 and net.json() == {"id": 1, "name": "Home lab", "description": None, "folder": "/srv/sync", "visible": True, "role": "admin"}
    url = f"{A}/networks/1/admin/conflicts"
    assert make_client().get(url).status_code == 401
    assert other.get(url).status_code == 403
    assert admin.get(url).status_code == 200 and admin.get(url).json() == []
    invite = admin.post(f"{A}/networks/1/admin/invites").json()["token"]
    assert other.post(f"{A}/networks/join", json={"token": invite, "folder": "/srv/sync"}).json() == {"network_id": 1, "role": "user"}
    assert other.get(url).status_code == 403
    assert other.get(url).json()["error"] == "admin_required"
    db.query(Membership).filter(Membership.user_id == 2).delete()
    db.commit()
    assert other.get(url).status_code == 403
    assert other.get(url).json()["error"] == "not_a_member"
    assert admin.get(f"{A}/networks/999/admin/conflicts").status_code == 403


def test_network_name_validation(login):
    c = login("a@example.com")
    assert c.post(f"{A}/networks", json={"name": "   ", "folder": "/srv/sync"}).status_code == 400
    assert c.post(f"{A}/networks", json={}).status_code == 400


def test_networks_list_requires_login(make_client):
    assert make_client().get(f"{A}/networks").status_code == 401


def test_networks_list_only_memberships_with_counts(login, make_client, db):
    admin = login("admin@example.com")
    member = login("member@example.com")
    outsider = login("outsider@example.com")
    admin.post(f"{A}/networks", json={"name": "Home lab", "folder": "/srv/sync"})
    admin.post(f"{A}/networks", json={"name": "Empty lab", "folder": "/srv/sync"})
    token = admin.post(f"{A}/networks/1/admin/invites").json()["token"]
    member.post(f"{A}/networks/join", json={"token": token, "folder": "/srv/sync"})
    seed_conflict(db)
    assert outsider.get(f"{A}/networks").json() == []
    rows = admin.get(f"{A}/networks").json()
    assert [r["name"] for r in rows] == ["Home lab", "Empty lab"]
    assert rows[0] == {
        "id": 1, "name": "Home lab", "description": None, "folder": "/srv/sync", "visible": True, "role": "admin",
        "created_at": rows[0]["created_at"], "member_count": 2, "open_conflicts": 1,
    }
    assert member.get(f"{A}/networks").json()[0]["role"] == "user"


def test_join_requires_matching_folder_name(login):
    admin = login("admin@example.com")
    joiner = login("joiner@example.com")
    admin.post(f"{A}/networks", json={"name": "Home lab", "folder": "/home/alice/SyncShare"})
    token = admin.post(f"{A}/networks/1/admin/invites").json()["token"]
    bad = joiner.post(f"{A}/networks/join", json={"token": token, "folder": "/home/bob/Other"})
    assert bad.status_code == 400 and bad.json()["error"] == "folder_mismatch"
    ok = joiner.post(f"{A}/networks/join", json={"token": token, "folder": "D:\\Sync\\SyncShare\\"})
    assert ok.status_code == 200 and ok.json() == {"network_id": 1, "role": "user"}


def test_discover_lists_visible_networks_only(login):
    admin = login("admin@example.com")
    other = login("other@example.com")
    admin.post(f"{A}/networks", json={"name": "Public", "description": "open", "folder": "/srv/sync"})
    admin.post(f"{A}/networks", json={"name": "Secret", "folder": "/srv/sync", "visible": False})
    rows = other.get(f"{A}/networks/discover").json()
    assert [r["name"] for r in rows] == ["Public"]
    assert rows[0] == {"id": 1, "name": "Public", "description": "open", "folder_name": "sync", "member_count": 1, "requested": False}
    assert admin.get(f"{A}/networks/discover").json() == []


def test_network_detail_member_only(login, make_client, db):
    admin = login("admin@example.com")
    member = login("member@example.com")
    outsider = login("outsider@example.com")
    admin.post(f"{A}/networks", json={"name": "Home lab", "description": "mesh", "folder": "/srv/sync"})
    token = admin.post(f"{A}/networks/1/admin/invites").json()["token"]
    member.post(f"{A}/networks/join", json={"token": token, "folder": "/srv/sync"})
    seed_conflict(db)
    assert make_client().get(f"{A}/networks/1").status_code == 401
    assert outsider.get(f"{A}/networks/1").status_code == 403
    assert admin.get(f"{A}/networks/999").status_code == 403
    body = member.get(f"{A}/networks/1").json()
    assert body["name"] == "Home lab" and body["description"] == "mesh"
    assert body["folder"] == "/srv/sync" and body["visible"] is True
    assert body["role"] == "user" and body["member_count"] == 2 and body["open_conflicts"] == 1
    assert body["created_at"]


def test_network_update_admin_only_and_partial(login):
    admin = login("admin@example.com")
    member = login("member@example.com")
    admin.post(f"{A}/networks", json={"name": "Home lab", "description": "mesh", "folder": "/srv/sync"})
    token = admin.post(f"{A}/networks/1/admin/invites").json()["token"]
    member.post(f"{A}/networks/join", json={"token": token, "folder": "/srv/sync"})
    assert member.patch(f"{A}/networks/1", json={"name": "Nope"}).status_code == 403
    assert admin.patch(f"{A}/networks/999", json={"name": "Nope"}).status_code == 403
    empty = admin.patch(f"{A}/networks/1", json={})
    assert empty.status_code == 400 and empty.json()["error"] == "nothing_to_update"
    assert admin.patch(f"{A}/networks/1", json={"name": "   "}).status_code == 400
    assert admin.patch(f"{A}/networks/1", json={"name": None}).status_code == 400
    assert admin.patch(f"{A}/networks/1", json={"visible": None}).status_code == 400
    r = admin.patch(f"{A}/networks/1", json={"name": "Renamed", "visible": False})
    assert r.status_code == 200
    assert r.json()["name"] == "Renamed" and r.json()["visible"] is False
    assert r.json()["description"] == "mesh" and r.json()["role"] == "admin"
    cleared = admin.patch(f"{A}/networks/1", json={"description": None})
    assert cleared.json()["description"] is None
    blank = admin.patch(f"{A}/networks/1", json={"description": "   "})
    assert blank.json()["description"] is None


def test_network_members_email_only_for_admin(login, make_client):
    admin = login("admin@example.com")
    member = login("member@example.com")
    outsider = login("outsider@example.com")
    admin.post(f"{A}/networks", json={"name": "Home lab", "folder": "/srv/sync"})
    token = admin.post(f"{A}/networks/1/admin/invites").json()["token"]
    member.post(f"{A}/networks/join", json={"token": token, "folder": "/srv/sync"})
    assert make_client().get(f"{A}/networks/1/members").status_code == 401
    assert outsider.get(f"{A}/networks/1/members").status_code == 403
    admin_rows = admin.get(f"{A}/networks/1/members").json()
    assert [r["role"] for r in admin_rows] == ["admin", "user"]
    assert [r["email"] for r in admin_rows] == ["admin@example.com", "member@example.com"]
    assert admin_rows[0]["name"] == "Test User" and admin_rows[0]["joined_at"]
    member_rows = member.get(f"{A}/networks/1/members").json()
    assert [r["email"] for r in member_rows] == [None, None]


def test_activity_read_member_only(login, make_client):
    admin = login("admin@example.com")
    member = login("member@example.com")
    outsider = login("outsider@example.com")
    admin.post(f"{A}/networks", json={"name": "Home lab", "folder": "/srv/sync"})
    token = admin.post(f"{A}/networks/1/admin/invites").json()["token"]
    member.post(f"{A}/networks/join", json={"token": token, "folder": "/srv/sync"})
    assert make_client().get(f"{A}/networks/1/activity").status_code == 401
    assert outsider.get(f"{A}/networks/1/activity").status_code == 403
    assert member.get(f"{A}/networks/1/activity").status_code == 200


def test_activity_latest_50_newest_first(login, db):
    c = login("admin@example.com")
    c.post(f"{A}/networks", json={"name": "Home lab", "folder": "/srv/sync"})
    for i in range(55):
        db.add(Activity(network_id=1, actor_user_id=1, kind="network_updated", detail=f"edit {i}"))
    db.commit()
    rows = c.get(f"{A}/networks/1/activity").json()
    assert len(rows) == 50
    assert rows[0]["detail"] == "edit 54" and rows[-1]["detail"] == "edit 5"


def test_activity_resolves_names_and_long_detail(login, db):
    c = login("admin@example.com", name="Alice")
    c.post(f"{A}/networks", json={"name": "Home lab", "folder": "/srv/sync"})
    long_path = "x" * 1024
    db.add(Activity(network_id=1, actor_user_id=1, subject_user_id=1, kind="member_removed", detail=long_path))
    db.commit()
    row = c.get(f"{A}/networks/1/activity").json()[0]
    assert row["actor_name"] == "Alice" and row["subject_name"] == "Alice"
    assert row["detail"] == long_path and row["created_at"]


def test_activity_logs_network_and_conflict_events(login, db):
    admin = login("admin@example.com", name="Alice")
    admin.post(f"{A}/networks", json={"name": "Home lab", "folder": "/srv/sync"})
    admin.patch(f"{A}/networks/1", json={"name": "Renamed"})
    seed_conflict(db)
    admin.post(f"{A}/networks/1/admin/conflicts/1/resolve", json={"keep": "main"})
    rows = admin.get(f"{A}/networks/1/activity").json()
    assert [r["kind"] for r in rows] == ["conflict_resolved", "network_updated", "network_created"]
    assert rows[0]["detail"] == "notes.txt" and rows[0]["actor_name"] == "Alice"
    assert rows[1]["actor_name"] == "Alice" and rows[1]["subject_name"] is None


def test_activity_logs_membership_events(login):
    admin = login("admin@example.com", name="Alice")
    joiner = login("joiner@example.com", name="Bob")
    admin.post(f"{A}/networks", json={"name": "Home lab", "folder": "/srv/SyncShare"})
    token = admin.post(f"{A}/networks/1/admin/invites").json()["token"]
    joiner.post(f"{A}/networks/1/join-requests", json={"folder": "/home/joe/SyncShare"})
    request_id = admin.get(f"{A}/networks/1/admin/requests").json()[0]["id"]
    admin.post(f"{A}/networks/1/admin/requests/{request_id}", json={"approve": True})
    rows = admin.get(f"{A}/networks/1/activity").json()
    kinds = [r["kind"] for r in rows]
    assert kinds[:4] == ["member_joined", "request_approved", "join_requested", "invite_created"]
    assert rows[1]["actor_name"] == "Alice" and rows[1]["subject_name"] == "Bob"
    assert rows[0]["actor_name"] == "Bob" and rows[0]["subject_name"] is None
    assert all(token not in (r["detail"] or "") for r in rows)


def test_activity_does_not_claim_a_join_for_an_existing_member(login):
    admin = login("admin@example.com")
    member = login("member@example.com")
    admin.post(f"{A}/networks", json={"name": "Home lab", "folder": "/srv/SyncShare"})
    token = admin.post(f"{A}/networks/1/admin/invites").json()["token"]
    member.post(f"{A}/networks/1/join-requests", json={"folder": "/srv/SyncShare"})
    request_id = admin.get(f"{A}/networks/1/admin/requests").json()[0]["id"]
    member.post(f"{A}/networks/join", json={"token": token, "folder": "/srv/SyncShare"})
    admin.post(f"{A}/networks/1/admin/requests/{request_id}", json={"approve": True})
    kinds = [r["kind"] for r in admin.get(f"{A}/networks/1/activity").json()]
    assert kinds.count("member_joined") == 1
    assert kinds[0] == "request_approved"


def test_member_removal_rules_and_access(login, db):
    admin = login("admin@example.com")
    second_admin = login("second@example.com")
    member = login("member@example.com")
    outsider = login("outsider@example.com")
    admin.post(f"{A}/networks", json={"name": "Home lab", "folder": "/srv/sync"})
    for invitee in (second_admin, member):
        token = admin.post(f"{A}/networks/1/admin/invites").json()["token"]
        invitee.post(f"{A}/networks/join", json={"token": token, "folder": "/srv/sync"})
    db.query(Membership).filter(Membership.network_id == 1, Membership.user_id == 2).update({"role": "admin"})
    db.commit()
    assert member.delete(f"{A}/networks/1/members/1").status_code == 403
    assert outsider.delete(f"{A}/networks/1/members/3").status_code == 403
    assert admin.delete(f"{A}/networks/1/members/1").status_code == 400
    assert admin.delete(f"{A}/networks/1/members/999").status_code == 404
    assert admin.delete(f"{A}/networks/1/members/2").json() == {"user_id": 2, "removed": True}
    assert admin.get(f"{A}/networks/1").json()["role"] == "admin"
    assert second_admin.get(f"{A}/networks/1").status_code == 403
    assert second_admin.get(f"{A}/networks/1/members").status_code == 403
    assert second_admin.get(f"{A}/networks/1/activity").status_code == 403
    assert admin.get(f"{A}/networks/1").json()["member_count"] == 2
    row = db.scalar(select(Activity).order_by(Activity.id.desc()))
    assert row.kind == "member_removed" and row.actor_user_id == 1 and row.subject_user_id == 2


def test_node_heartbeat_requires_the_node_key(login, make_client):
    admin = login("admin@example.com")
    admin.post(f"{A}/networks", json={"name": "Home lab", "folder": "/srv/sync"})
    url = f"{A}/networks/1/nodes/alice-pc"
    assert make_client().put(url, json={"hostname": "alice-host"}).status_code == 401
    assert make_client().put(url, json={"hostname": "alice-host"}, headers={"X-Node-Key": "wrong"}).status_code == 401
    ok = make_client().put(url, json={"hostname": "alice-host"}, headers={"X-Node-Key": "test-node-key"})
    assert ok.status_code == 200
    assert ok.json()["node_id"] == "alice-pc" and ok.json()["hostname"] == "alice-host"
    assert ok.json()["last_seen"]
    again = make_client().put(url, json={"hostname": "renamed-host", "ip": "192.168.1.20"},
                              headers={"X-Node-Key": "test-node-key"})
    assert again.json()["hostname"] == "renamed-host" and again.json()["ip"] == "192.168.1.20"
    missing = make_client().put(f"{A}/networks/999/nodes/alice-pc", json={"hostname": "x"},
                                headers={"X-Node-Key": "test-node-key"})
    assert missing.status_code == 404


def test_node_change_report_is_idempotent_and_feeds_files(login, make_client, db):
    admin = login("admin@example.com")
    admin.post(f"{A}/networks", json={"name": "Home lab", "folder": "/srv/sync"})
    node = make_client()
    headers = {"X-Node-Key": "test-node-key"}
    change = {"change_id": "11111111-1111-1111-1111-111111111111", "path": "notes.txt",
              "base_version": 0, "new_version": 1, "node_id": "alice-pc", "hash": "a" * 64}
    first = node.post(f"{A}/networks/1/changes", json=change, headers=headers)
    assert first.status_code == 200 and first.json()["new_version"] == 1
    assert first.json()["deleted"] is False
    again = node.post(f"{A}/networks/1/changes", json=change, headers=headers)
    assert again.status_code == 200 and again.json()["change_id"] == change["change_id"]
    newer = node.post(f"{A}/networks/1/changes", headers=headers,
                      json={**change, "change_id": "22222222-2222-2222-2222-222222222222",
                            "base_version": 1, "new_version": 2, "hash": "b" * 64})
    assert newer.json()["new_version"] == 2
    stale = node.post(f"{A}/networks/1/changes", headers=headers,
                      json={**change, "change_id": "33333333-3333-3333-3333-333333333333",
                            "base_version": 0, "new_version": 1, "hash": "c" * 64})
    assert stale.status_code == 200
    listed = node.get(f"{A}/networks/1/changes", headers=headers).json()
    assert [r["new_version"] for r in listed] == [1, 2, 1]
    db.expire_all()
    mirrored = db.scalar(select(SyncFile).where(SyncFile.path == "notes.txt"))
    assert mirrored.version == 2 and mirrored.hash == "b" * 64
    tomb = node.post(f"{A}/networks/1/changes", headers=headers,
                     json={**change, "change_id": "44444444-4444-4444-4444-444444444444",
                           "base_version": 2, "new_version": 3, "hash": "", "deleted": True})
    assert tomb.json()["deleted"] is True
    assert db.scalar(select(SyncFile).where(SyncFile.path == "notes.txt")) is None
    late = node.post(f"{A}/networks/1/changes", headers=headers,
                     json={**change, "change_id": "late", "new_version": 2, "hash": "c" * 64})
    assert late.status_code == 200
    assert db.scalar(select(SyncFile).where(SyncFile.path == "notes.txt")) is None
    recreated = node.post(f"{A}/networks/1/changes", headers=headers,
                          json={**change, "change_id": "recreated", "base_version": 3, "new_version": 4})
    assert recreated.status_code == 200
    db.expire_all()
    assert db.scalar(select(SyncFile).where(SyncFile.path == "notes.txt")).version == 4
    assert node.get(f"{A}/networks/1/changes?since=2999-01-01T00:00:00Z", headers=headers).json() == []
    assert node.post(f"{A}/networks/1/changes", json=change).status_code == 401


def test_node_changes_cursor_advances_past_rows_that_share_a_timestamp(login, make_client, db):
    admin = login("admin@example.com")
    assert admin.post(f"{A}/networks", json={"name": "Home lab", "folder": "/srv/sync"}).status_code == 201
    stamp = datetime(2026, 12, 13, microsecond=123456, tzinfo=timezone.utc)
    db.add_all(
        Change(change_id=f"event-{index:04}", network_id=1, path="notes.txt",
               base_version=0, new_version=1, node_id="alice-pc", hash="a" * 64, created_at=stamp)
        for index in range(501)
    )
    db.commit()
    node = make_client()
    headers = {"X-Node-Key": "test-node-key"}
    path = f"{A}/networks/1/changes"
    first = node.get(path, headers=headers).json()
    assert len(first) == 500 and first[-1]["created_at"].endswith(".123456Z")
    second = node.get(path, headers=headers,
                      params={"since": first[-1]["created_at"], "after_id": first[-1]["change_id"]})
    assert second.status_code == 200
    assert [entry["change_id"] for entry in second.json()] == ["event-0500"]


def test_node_conflict_report_dedupes_while_open(login, make_client):
    admin = login("admin@example.com")
    admin.post(f"{A}/networks", json={"name": "Home lab", "folder": "/srv/sync"})
    node = make_client()
    headers = {"X-Node-Key": "test-node-key"}
    body = {"path": "notes.txt", "base_version": 4, "main_node_id": "bob-laptop",
            "main_hash": "b" * 64, "other_node_id": "alice-pc", "other_hash": "a" * 64}
    first = node.post(f"{A}/networks/1/conflicts", json=body, headers=headers)
    assert first.status_code == 200 and first.json()["main"] == {"node_id": "bob-laptop", "hash": "b" * 64}
    second = node.post(f"{A}/networks/1/conflicts", json=body, headers=headers)
    assert second.json()["id"] == first.json()["id"]
    admin.post(f"{A}/networks/1/admin/conflicts/{first.json()['id']}/resolve", json={"keep": "main"})
    third = node.post(f"{A}/networks/1/conflicts", json=body, headers=headers)
    assert third.json()["id"] != first.json()["id"]
    assert node.post(f"{A}/networks/1/conflicts", json=body).status_code == 401


def test_join_request_rules_and_pending_flag(login, make_client):
    admin = login("admin@example.com")
    joiner = login("joiner@example.com")
    admin.post(f"{A}/networks", json={"name": "Home lab", "folder": "/srv/SyncShare"})
    admin.post(f"{A}/networks", json={"name": "Secret", "folder": "/srv/SyncShare", "visible": False})
    assert make_client().get(f"{A}/networks/discover").status_code == 401
    assert make_client().post(f"{A}/networks/1/join-requests", json={"folder": "SyncShare"}).status_code == 401
    assert joiner.post(f"{A}/networks/999/join-requests", json={"folder": "SyncShare"}).status_code == 404
    mismatch = joiner.post(f"{A}/networks/1/join-requests", json={"folder": "/home/joe/Other"})
    assert mismatch.status_code == 400 and mismatch.json()["error"] == "folder_mismatch"
    ok = joiner.post(f"{A}/networks/1/join-requests", json={"folder": "/home/joe/SyncShare"})
    assert ok.status_code == 200 and ok.json() == {"network_id": 1, "status": "pending"}
    dup = joiner.post(f"{A}/networks/1/join-requests", json={"folder": "/home/joe/SyncShare"})
    assert dup.status_code == 400 and dup.json()["error"] == "request_pending"
    assert joiner.get(f"{A}/networks/discover").json()[0]["requested"] is True
    assert joiner.get(f"{A}/networks").json() == []
    hidden = joiner.post(f"{A}/networks/2/join-requests", json={"folder": "/home/joe/SyncShare"})
    assert hidden.status_code == 400 and hidden.json()["error"] == "network_not_visible"
    admin_join = admin.post(f"{A}/networks/1/join-requests", json={"folder": "/srv/SyncShare"})
    assert admin_join.status_code == 400 and admin_join.json()["error"] == "already_member"


def test_admin_approves_and_denies_requests(login, make_client):
    admin = login("admin@example.com")
    joiner = login("joiner@example.com")
    other = login("other@example.com")
    admin.post(f"{A}/networks", json={"name": "Home lab", "folder": "/srv/SyncShare"})
    joiner.post(f"{A}/networks/1/join-requests", json={"folder": "/home/joe/SyncShare"})
    other.post(f"{A}/networks/1/join-requests", json={"folder": "/home/oth/SyncShare"})
    assert make_client().get(f"{A}/networks/1/admin/requests").status_code == 401
    assert joiner.get(f"{A}/networks/1/admin/requests").status_code == 403
    rows = admin.get(f"{A}/networks/1/admin/requests").json()
    assert [(r["user_email"], r["folder"]) for r in rows] == [
        ("joiner@example.com", "/home/joe/SyncShare"),
        ("other@example.com", "/home/oth/SyncShare"),
    ]
    assert rows[0]["user_name"] == "Test User"
    ok = admin.post(f"{A}/networks/1/admin/requests/{rows[0]['id']}", json={"approve": True})
    assert ok.json() == {"id": rows[0]["id"], "status": "approved"}
    assert joiner.get(f"{A}/networks").json()[0]["role"] == "user"
    denied = admin.post(f"{A}/networks/1/admin/requests/{rows[1]['id']}", json={"approve": False})
    assert denied.json()["status"] == "denied"
    again = admin.post(f"{A}/networks/1/admin/requests/{rows[1]['id']}", json={"approve": True})
    assert again.status_code == 400 and again.json()["error"] == "already_decided"
    assert admin.get(f"{A}/networks/1/admin/requests").json() == []


def test_approve_when_already_a_member(login):
    admin = login("admin@example.com")
    joiner = login("joiner@example.com")
    admin.post(f"{A}/networks", json={"name": "Home lab", "folder": "/srv/SyncShare"})
    joiner.post(f"{A}/networks/1/join-requests", json={"folder": "/home/joe/SyncShare"})
    token = admin.post(f"{A}/networks/1/admin/invites").json()["token"]
    joiner.post(f"{A}/networks/join", json={"token": token, "folder": "/home/joe/SyncShare"})
    rid = admin.get(f"{A}/networks/1/admin/requests").json()[0]["id"]
    r = admin.post(f"{A}/networks/1/admin/requests/{rid}", json={"approve": True})
    assert r.status_code == 200 and r.json()["status"] == "approved"
    assert len(admin.get(f"{A}/networks").json()) == 1


def test_decision_is_atomic_with_stale_session(login, db):
    import pytest
    from backend.errors import ApiError
    from backend.routes.admin import apply_decision
    from backend.tests.conftest import TestSession

    admin = login("admin@example.com")
    joiner = login("joiner@example.com")
    admin.post(f"{A}/networks", json={"name": "Home lab", "folder": "/srv/SyncShare"})
    joiner.post(f"{A}/networks/1/join-requests", json={"folder": "/home/joe/SyncShare"})

    stale = TestSession()
    assert stale.scalar(select(JoinRequest)).status == "pending"

    ok = admin.post(f"{A}/networks/1/admin/requests/1", json={"approve": True})
    assert ok.json()["status"] == "approved"

    with pytest.raises(ApiError) as exc:
        apply_decision(stale, 1, 1, False, admin_id=1)
    assert exc.value.status == 400 and exc.value.error == "already_decided"
    stale.close()
    assert db.scalar(select(JoinRequest)).status == "approved"
    assert db.scalar(select(Membership).where(Membership.user_id == 2)) is not None


def test_invite_rules(login, db):
    admin = login("admin@example.com")
    u2 = login("u2@example.com")
    u3 = login("u3@example.com")
    admin.post(f"{A}/networks", json={"name": "n", "folder": "/srv/sync"})
    tok = admin.post(f"{A}/networks/1/admin/invites").json()["token"]
    stored = db.scalar(select(Invite))
    assert stored.token_hash == hash_token(tok) and tok not in stored.token_hash
    assert u2.post(f"{A}/networks/1/admin/invites").status_code == 403
    assert u2.post(f"{A}/networks/join", json={"token": tok, "folder": "/srv/sync"}).status_code == 200
    reuse = u3.post(f"{A}/networks/join", json={"token": tok, "folder": "/srv/sync"})
    assert reuse.status_code == 400 and reuse.json()["error"] == "invite_invalid"
    assert u3.post(f"{A}/networks/join", json={"token": "unknown", "folder": "/srv/sync"}).json()["error"] == "invite_invalid"
    tok2 = admin.post(f"{A}/networks/1/admin/invites").json()["token"]
    dup = u2.post(f"{A}/networks/join", json={"token": tok2, "folder": "/srv/sync"})
    assert dup.status_code == 400 and dup.json()["error"] == "already_member"
    assert u3.post(f"{A}/networks/join", json={"token": tok2, "folder": "/srv/sync"}).status_code == 200


def test_invite_expiry(login, db):
    admin = login("admin@example.com")
    u2 = login("u2@example.com")
    admin.post(f"{A}/networks", json={"name": "n", "folder": "/srv/sync"})
    tok = admin.post(f"{A}/networks/1/admin/invites").json()["token"]
    inv = db.scalar(select(Invite))
    inv.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    db.commit()
    r = u2.post(f"{A}/networks/join", json={"token": tok, "folder": "/srv/sync"})
    assert r.status_code == 400 and r.json()["error"] == "invite_invalid"


def test_invite_lifetime_is_24h(login, db):
    admin = login("admin@example.com")
    admin.post(f"{A}/networks", json={"name": "n", "folder": "/srv/sync"})
    admin.post(f"{A}/networks/1/admin/invites")
    inv = db.scalar(select(Invite))
    exp = inv.expires_at if inv.expires_at.tzinfo else inv.expires_at.replace(tzinfo=timezone.utc)
    assert timedelta(hours=23, minutes=59) < exp - datetime.now(timezone.utc) <= timedelta(hours=24)


def seed_conflict(db, network_id=1):
    db.add(SyncFile(network_id=network_id, path="notes.txt", version=5, hash="b" * 64, updated_by_node="bob-laptop"))
    db.add(Conflict(network_id=network_id, path="notes.txt", base_version=4, main_node_id="bob-laptop",
                    main_hash="b" * 64, other_node_id="alice-pc", other_hash="a" * 64))
    db.commit()


def test_conflicts_list_and_resolve(login, db):
    admin = login("admin@example.com")
    admin.post(f"{A}/networks", json={"name": "n", "folder": "/srv/sync"})
    admin.post(f"{A}/networks", json={"name": "m", "folder": "/srv/sync"})
    seed_conflict(db)
    listed = admin.get(f"{A}/networks/1/admin/conflicts").json()
    assert listed[0]["main"] == {"node_id": "bob-laptop", "hash": "b" * 64}
    assert listed[0]["other"]["node_id"] == "alice-pc" and listed[0]["base_version"] == 4
    assert admin.post(f"{A}/networks/1/admin/conflicts/1/resolve", json={"keep": "both"}).json()["error"] == "invalid_choice"
    assert admin.post(f"{A}/networks/2/admin/conflicts/1/resolve", json={"keep": "main"}).status_code == 404
    assert admin.post(f"{A}/networks/1/admin/conflicts/99/resolve", json={"keep": "main"}).status_code == 404
    assert admin.post(f"{A}/networks/1/admin/conflicts/1/resolve", json={}).status_code == 400
    r = admin.post(f"{A}/networks/1/admin/conflicts/1/resolve", json={"keep": "other"})
    assert r.status_code == 200 and r.json() == {"id": 1, "status": "resolved", "file_path": "notes.txt", "new_version": 6}
    f = db.scalar(select(SyncFile))
    assert f.version == 6 and f.hash == "a" * 64
    ch = db.scalar(select(Change))
    assert ch.base_version == 5 and ch.new_version == 6 and ch.hash == "a" * 64
    again = admin.post(f"{A}/networks/1/admin/conflicts/1/resolve", json={"keep": "main"})
    assert again.status_code == 400 and again.json()["error"] == "already_resolved"
    assert admin.get(f"{A}/networks/1/admin/conflicts").json() == []


def test_resolve_needs_admin(login, db):
    admin = login("admin@example.com")
    user = login("u@example.com")
    admin.post(f"{A}/networks", json={"name": "n", "folder": "/srv/sync"})
    tok = admin.post(f"{A}/networks/1/admin/invites").json()["token"]
    user.post(f"{A}/networks/join", json={"token": tok, "folder": "/srv/sync"})
    seed_conflict(db)
    assert user.post(f"{A}/networks/1/admin/conflicts/1/resolve", json={"keep": "main"}).status_code == 403


def test_records_crud_and_isolation(login, make_client, db):
    a = login("a@example.com")
    b = login("b@example.com")
    assert make_client().get(f"{A}/records").status_code == 401
    r = a.post(f"{A}/records", json={"title": "Form 1", "phone": "03001234567", "description": "Lab record"})
    assert r.status_code == 201 and r.json()["phone"] == "03001234567"
    assert r.json()["description"] == "Lab record"
    row = db.scalar(select(Record))
    assert "03001234567" not in row.phone_encrypted and decrypt_text(row.phone_encrypted) == "03001234567"
    assert row.description == "Lab record"
    assert a.get(f"{A}/records").json() == [r.json()]
    assert a.get(f"{A}/records/1").json() == r.json()
    assert b.get(f"{A}/records").json() == []
    assert b.get(f"{A}/records/1").status_code == 404
    assert b.put(f"{A}/records/1", json={"title": "x"}).status_code == 404
    assert b.delete(f"{A}/records/1").status_code == 404
    up = a.put(f"{A}/records/1", json={"title": "Form 1b", "description": "Revised during the lab"})
    assert up.status_code == 200 and up.json()["title"] == "Form 1b" and up.json()["phone"] is None
    assert a.get(f"{A}/records/1").json()["description"] == "Revised during the lab"
    assert a.put(f"{A}/records/1", json={"title": "Form 1c"}).json()["description"] is None
    assert a.delete(f"{A}/records/1").status_code == 200
    assert a.get(f"{A}/records/1").status_code == 404
    assert a.post(f"{A}/records", json={"title": "t", "phone": "abc"}).status_code == 400
    invalid = a.post(f"{A}/records", json={"title": "Form 2", "description": "x" * 1001})
    assert invalid.status_code == 400 and "description" in invalid.json()["fields"]
    legacy_body = a.post(f"{A}/records", json={"title": "Form without description"})
    assert legacy_body.status_code == 201 and legacy_body.json()["description"] is None
