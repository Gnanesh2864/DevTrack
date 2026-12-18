"""Comprehensive backend API, RBAC, caching, security, and integration tests."""

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from tests.conftest import auth_headers, register_user


def test_health_endpoint(client: TestClient) -> None:
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["mongodb"] == "connected"
    assert body["redis"] == "connected"


def test_auth_register_login_refresh_logout(client: TestClient) -> None:
    # Register
    reg = register_user(client, "alice@example.com", "Pass1234!", "Alice Owner")
    assert reg["user"]["email"] == "alice@example.com"
    assert "password_hash" not in reg["user"]
    csrf = reg["csrf_token"]

    # Duplicate register fails with 409
    dup = client.post(
        "/api/v1/auth/register",
        json={"email": "alice@example.com", "password": "Pass1234!", "full_name": "Alice Dup"},
    )
    assert dup.status_code == 409

    # Invalid login returns 401
    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "WrongPassword9!"},
    )
    assert bad_login.status_code == 401

    # Valid login succeeds and sets cookies
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "Pass1234!"},
    )
    assert login.status_code == 200
    login_data = login.json()
    csrf = login_data["csrf_token"]

    # Refresh without CSRF header fails
    no_csrf = client.post("/api/v1/auth/refresh")
    assert no_csrf.status_code == 401

    # Refresh with CSRF header succeeds and rotates token
    refreshed = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": csrf})
    assert refreshed.status_code == 200
    new_token = refreshed.json()["access_token"]

    # Me endpoint works
    me = client.get("/api/v1/auth/me", headers=auth_headers(new_token))
    assert me.status_code == 200
    assert me.json()["full_name"] == "Alice Owner"

    # Update profile
    upd = client.patch(
        "/api/v1/users/me",
        headers=auth_headers(new_token),
        json={"full_name": "Alice Updated", "job_title": "Staff Engineer"},
    )
    assert upd.status_code == 200
    assert upd.json()["job_title"] == "Staff Engineer"

    # Change password
    pw = client.post(
        "/api/v1/users/me/change-password",
        headers=auth_headers(new_token),
        json={"current_password": "Pass1234!", "new_password": "NewPassword99!"},
    )
    assert pw.status_code == 200

    # Old password fails, new password works
    old_try = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "Pass1234!"},
    )
    assert old_try.status_code == 401
    new_try = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "NewPassword99!"},
    )
    assert new_try.status_code == 200

    # Logout clears session
    out = client.post("/api/v1/auth/logout")
    assert out.status_code == 200


def test_login_rate_limiting_with_redis(client: TestClient) -> None:
    register_user(client, "rate@example.com", "Pass1234!", "Rate User")
    for _ in range(5):
        res = client.post(
            "/api/v1/auth/login",
            json={"email": "rate@example.com", "password": "WrongPassword1!"},
        )
        assert res.status_code == 401
    blocked = client.post(
        "/api/v1/auth/login",
        json={"email": "rate@example.com", "password": "WrongPassword1!"},
    )
    assert blocked.status_code == 429
    assert "retry-after" in {k.lower() for k in blocked.headers.keys()}


def test_protected_routes_require_auth(client: TestClient) -> None:
    assert client.get("/api/v1/workspaces").status_code == 401
    assert client.get("/api/v1/tasks").status_code == 401
    assert client.get("/api/v1/auth/me").status_code == 401


def test_end_to_end_workspace_project_task_comment_dashboard_workflow(client: TestClient) -> None:
    # 1. Register Owner, Member, and Outsider
    owner = register_user(client, "owner@team.dev", "Pass1234!", "Olivia Owner")
    member = register_user(client, "member@team.dev", "Pass1234!", "Max Member")
    outsider = register_user(client, "outsider@other.dev", "Pass1234!", "Oscar Outsider")

    owner_h = auth_headers(owner["access_token"])
    member_h = auth_headers(member["access_token"])
    outsider_h = auth_headers(outsider["access_token"])

    # 2. Owner creates workspace
    ws_res = client.post(
        "/api/v1/workspaces",
        headers=owner_h,
        json={"name": "Engineering Hub", "description": "Core team workspace"},
    )
    assert ws_res.status_code == 201
    ws = ws_res.json()
    ws_id = ws["id"]
    assert ws["current_user_role"] == "owner"

    # Outsider cannot access workspace (IDOR check)
    assert client.get(f"/api/v1/workspaces/{ws_id}", headers=outsider_h).status_code == 403
    assert client.get(f"/api/v1/dashboard/overview?workspace_id={ws_id}", headers=outsider_h).status_code == 403

    # 3. Owner adds Member
    add_m = client.post(
        f"/api/v1/members/workspaces/{ws_id}",
        headers=owner_h,
        json={"email": "member@team.dev", "role": "member"},
    )
    assert add_m.status_code == 201

    # Member cannot delete workspace or create projects
    assert client.delete(f"/api/v1/workspaces/{ws_id}", headers=member_h).status_code == 403
    assert (
        client.post(
            "/api/v1/projects",
            headers=member_h,
            json={"workspace_id": ws_id, "name": "Unauthorized Project"},
        ).status_code
        == 403
    )

    # 4. Owner creates project
    proj_res = client.post(
        "/api/v1/projects",
        headers=owner_h,
        json={
            "workspace_id": ws_id,
            "name": "API Revamp",
            "key": "API",
            "description": "Rewrite v2 endpoints",
            "status": "active",
        },
    )
    assert proj_res.status_code == 201
    proj_id = proj_res.json()["id"]

    # Member cannot delete project
    assert client.delete(f"/api/v1/projects/{proj_id}", headers=member_h).status_code == 403

    # 5. Create tasks & assign to Member
    overdue_date = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()
    future_date = (datetime.now(timezone.utc) + timedelta(days=5)).isoformat()

    t1 = client.post(
        "/api/v1/tasks",
        headers=owner_h,
        json={
            "project_id": proj_id,
            "title": "Build JWT refresh rotation",
            "description": "Rotate refresh tokens with SHA-256 hashing",
            "assignee_id": member["user"]["id"],
            "priority": "critical",
            "status": "todo",
            "labels": ["Security", "Auth"],
            "due_date": overdue_date,
        },
    )
    assert t1.status_code == 201
    task1 = t1.json()
    assert task1["identifier"] == "API-1"
    assert task1["is_overdue"] is True
    assert task1["labels"] == ["security", "auth"]

    t2 = client.post(
        "/api/v1/tasks",
        headers=member_h,
        json={
            "project_id": proj_id,
            "title": "Write Redis caching docs",
            "description": "Explain TTL and invalidation strategy",
            "priority": "medium",
            "status": "backlog",
            "labels": ["docs"],
            "due_date": future_date,
        },
    )
    assert t2.status_code == 201
    task2 = t2.json()
    assert task2["identifier"] == "API-2"

    # 6. Move task status (Kanban DnD) and verify persistence
    move_res = client.patch(
        f"/api/v1/tasks/{task1['id']}/move",
        headers=member_h,
        json={"status": "done", "position": 0},
    )
    assert move_res.status_code == 200
    assert move_res.json()["status"] == "done"
    assert move_res.json()["completed_at"] is not None
    assert move_res.json()["is_overdue"] is False

    # 7. Comments: create, edit own, block other user editing/deleting
    c_res = client.post(
        f"/api/v1/comments/tasks/{task1['id']}",
        headers=member_h,
        json={"content": "Completed with unit tests!"},
    )
    assert c_res.status_code == 201
    comment_id = c_res.json()["id"]

    # Owner cannot edit Member's comment
    assert (
        client.patch(
            f"/api/v1/comments/{comment_id}",
            headers=owner_h,
            json={"content": "Tampered"},
        ).status_code
        == 403
    )
    assert client.delete(f"/api/v1/comments/{comment_id}", headers=owner_h).status_code == 403

    # Member can edit own comment
    c_upd = client.patch(
        f"/api/v1/comments/{comment_id}",
        headers=member_h,
        json={"content": "Completed with unit & integration tests!"},
    )
    assert c_upd.status_code == 200
    assert c_upd.json()["is_edited"] is True

    # 8. Search, filtering, sorting, and pagination
    s_res = client.get(
        f"/api/v1/tasks?workspace_id={ws_id}&search=JWT&priority=critical",
        headers=owner_h,
    )
    assert s_res.status_code == 200
    assert s_res.json()["total"] == 1
    assert s_res.json()["items"][0]["identifier"] == "API-1"

    p_res = client.get(
        f"/api/v1/tasks?workspace_id={ws_id}&page=1&page_size=1",
        headers=owner_h,
    )
    assert p_res.status_code == 200
    assert p_res.json()["total"] == 2
    assert p_res.json()["total_pages"] == 2
    assert len(p_res.json()["items"]) == 1

    # NoSQL regex injection characters should be safely escaped
    inj = client.get(
        f"/api/v1/tasks?workspace_id={ws_id}&search=(.*)+[",
        headers=owner_h,
    )
    assert inj.status_code == 200
    assert inj.json()["total"] == 0

    # 9. Dashboard analytics + Redis caching + invalidation on mutation
    d1 = client.get(f"/api/v1/dashboard/overview?workspace_id={ws_id}", headers=owner_h)
    assert d1.status_code == 200
    dash1 = d1.json()
    assert dash1["cache_hit"] is False
    assert dash1["total_projects"] == 1
    assert dash1["total_tasks"] == 2
    assert dash1["completed_tasks"] == 1
    assert dash1["pending_tasks"] == 1

    # Second read hits Redis cache
    d2 = client.get(f"/api/v1/dashboard/overview?workspace_id={ws_id}", headers=owner_h)
    assert d2.status_code == 200
    assert d2.json()["cache_hit"] is True

    # Mutating a task invalidates cache
    client.patch(
        f"/api/v1/tasks/{task2['id']}",
        headers=owner_h,
        json={"status": "in_progress"},
    )
    d3 = client.get(f"/api/v1/dashboard/overview?workspace_id={ws_id}", headers=owner_h)
    assert d3.status_code == 200
    dash3 = d3.json()
    assert dash3["cache_hit"] is False
    assert dash3["in_progress_tasks"] == 1
    assert dash3["pending_tasks"] == 0

    # 10. Activity history
    act = client.get(f"/api/v1/activities?workspace_id={ws_id}", headers=owner_h)
    assert act.status_code == 200
    assert act.json()["total"] >= 5

    # 11. Workspace summary cache works
    ws_sum = client.get(f"/api/v1/workspaces/{ws_id}/summary", headers=owner_h)
    assert ws_sum.status_code == 200
    assert ws_sum.json()["completion_rate"] == 50.0

    # 12. Archive & delete project + delete workspace cascade
    arch = client.post(f"/api/v1/projects/{proj_id}/archive", headers=owner_h)
    assert arch.status_code == 200
    assert arch.json()["status"] == "archived"

    del_ws = client.delete(f"/api/v1/workspaces/{ws_id}", headers=owner_h)
    assert del_ws.status_code == 200
    assert client.get(f"/api/v1/workspaces/{ws_id}", headers=owner_h).status_code == 404


def test_task_deletion_permissions(client: TestClient) -> None:
    owner = register_user(client, "o2@team.dev", "Pass1234!", "Owner Two")
    m1 = register_user(client, "m1@team.dev", "Pass1234!", "Member One")
    m2 = register_user(client, "m2@team.dev", "Pass1234!", "Member Two")

    oh, m1h, m2h = (
        auth_headers(owner["access_token"]),
        auth_headers(m1["access_token"]),
        auth_headers(m2["access_token"]),
    )

    ws_id = client.post("/api/v1/workspaces", headers=oh, json={"name": "Perm WS"}).json()["id"]
    client.post(f"/api/v1/members/workspaces/{ws_id}", headers=oh, json={"email": "m1@team.dev", "role": "member"})
    client.post(f"/api/v1/members/workspaces/{ws_id}", headers=oh, json={"email": "m2@team.dev", "role": "member"})
    proj_id = client.post("/api/v1/projects", headers=oh, json={"workspace_id": ws_id, "name": "Perm Proj"}).json()["id"]

    t_id = client.post("/api/v1/tasks", headers=m1h, json={"project_id": proj_id, "title": "M1 Task"}).json()["id"]

    # Member 2 cannot delete Member 1's task
    assert client.delete(f"/api/v1/tasks/{t_id}", headers=m2h).status_code == 403
    # Member 1 (reporter) can delete own task
    assert client.delete(f"/api/v1/tasks/{t_id}", headers=m1h).status_code == 200


def test_role_escalation_and_last_owner_protection(client: TestClient) -> None:
    owner = register_user(client, "boss@team.dev", "Pass1234!", "Boss")
    admin = register_user(client, "adm@team.dev", "Pass1234!", "Admin User")
    oh, ah = auth_headers(owner["access_token"]), auth_headers(admin["access_token"])

    ws_id = client.post("/api/v1/workspaces", headers=oh, json={"name": "RBAC WS"}).json()["id"]
    client.post(f"/api/v1/members/workspaces/{ws_id}", headers=oh, json={"email": "adm@team.dev", "role": "admin"})

    # Admin cannot promote self to Owner
    esc = client.patch(
        f"/api/v1/members/workspaces/{ws_id}/{admin['user']['id']}",
        headers=ah,
        json={"role": "owner"},
    )
    assert esc.status_code == 403

    # Last owner cannot demote or remove themselves
    dem = client.patch(
        f"/api/v1/members/workspaces/{ws_id}/{owner['user']['id']}",
        headers=oh,
        json={"role": "admin"},
    )
    assert dem.status_code == 422
    rem = client.delete(f"/api/v1/members/workspaces/{ws_id}/{owner['user']['id']}", headers=oh)
    assert rem.status_code == 422


def test_project_members_and_task_sorting_and_overdue_filter(client: TestClient) -> None:
    owner = register_user(client, "pm_owner@team.dev", "Pass1234!", "PM Owner")
    member = register_user(client, "pm_member@team.dev", "Pass1234!", "PM Member")
    oh = auth_headers(owner["access_token"])

    ws_id = client.post("/api/v1/workspaces", headers=oh, json={"name": "Sort WS"}).json()["id"]
    client.post(f"/api/v1/members/workspaces/{ws_id}", headers=oh, json={"email": "pm_member@team.dev", "role": "member"})
    proj_id = client.post("/api/v1/projects", headers=oh, json={"workspace_id": ws_id, "name": "Sort Proj"}).json()["id"]

    # Add project member
    pm_add = client.post(
        f"/api/v1/members/projects/{proj_id}",
        headers=oh,
        json={"user_id": member["user"]["id"]},
    )
    assert pm_add.status_code == 201
    pm_list = client.get(f"/api/v1/members/projects/{proj_id}", headers=oh)
    assert len(pm_list.json()) == 2

    # Remove project member
    assert client.delete(f"/api/v1/members/projects/{proj_id}/{member['user']['id']}", headers=oh).status_code == 200

    # Create tasks with different priorities and due dates
    past = (datetime.now(timezone.utc) - timedelta(days=3)).isoformat()
    future = (datetime.now(timezone.utc) + timedelta(days=10)).isoformat()
    t_low = client.post(
        "/api/v1/tasks",
        headers=oh,
        json={"project_id": proj_id, "title": "Low Future", "priority": "low", "due_date": future},
    ).json()
    client.post(
        "/api/v1/tasks",
        headers=oh,
        json={"project_id": proj_id, "title": "Critical Overdue", "priority": "critical", "due_date": past, "labels": ["urgent"]},
    )

    by_prio = client.get(f"/api/v1/tasks?project_id={proj_id}&sort_by=priority&sort_dir=desc", headers=oh).json()
    assert by_prio["items"][0]["priority"] == "critical"

    overdue_only = client.get(f"/api/v1/tasks?project_id={proj_id}&overdue=true", headers=oh).json()
    assert overdue_only["total"] == 1
    assert overdue_only["items"][0]["title"] == "Critical Overdue"

    by_label = client.get(f"/api/v1/tasks?project_id={proj_id}&label=urgent", headers=oh).json()
    assert by_label["total"] == 1

    # Task history endpoint
    hist = client.get(f"/api/v1/tasks/{t_low['id']}/history", headers=oh).json()
    assert hist["total"] >= 1


def test_graceful_degradation_without_redis(client: TestClient) -> None:
    from app.database.redis import redis_manager

    saved_client = redis_manager.client
    redis_manager.client = None
    try:
        health = client.get("/api/v1/health").json()
        assert health["status"] == "degraded"
        assert health["mongodb"] == "connected"
        assert health["redis"] == "degraded"

        # Registration & workspace creation still work cleanly without Redis
        user = register_user(client, "degraded@team.dev", "Pass1234!", "Degraded User")
        ws = client.post(
            "/api/v1/workspaces",
            headers=auth_headers(user["access_token"]),
            json={"name": "Resilient WS"},
        )
        assert ws.status_code == 201
        dash = client.get(
            f"/api/v1/dashboard/overview?workspace_id={ws.json()['id']}",
            headers=auth_headers(user["access_token"]),
        )
        assert dash.status_code == 200
        assert dash.json()["cache_hit"] is False
    finally:
        redis_manager.client = saved_client


def test_seed_script_idempotency() -> None:
    import mongomock

    from app.database.mongodb import mongo_manager
    from scripts.seed import seed_database

    mock_client = mongomock.MongoClient(tz_aware=True)
    mongo_manager.connect(client_override=mock_client, db_name_override="devtrack_seed_test")
    # Monkeypatch connect so seed reuses mock client
    orig_connect = mongo_manager.connect
    mongo_manager.connect = lambda *a, **kw: mongo_manager.db  # type: ignore[method-assign]
    try:
        seed_database()
        db = mongo_manager.get_db()
        first_users = db.users.count_documents({})
        first_tasks = db.tasks.count_documents({})
        assert first_users == 4
        assert first_tasks == 18

        # Run a second time to verify idempotency
        seed_database()
        assert db.users.count_documents({}) == first_users
        assert db.tasks.count_documents({}) == first_tasks
    finally:
        mongo_manager.connect = orig_connect  # type: ignore[method-assign]
        mongo_manager.disconnect()


def test_refresh_token_reuse_detection(client: TestClient) -> None:
    register_user(client, "reuse@team.dev", "Pass1234!", "Reuse User")
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "reuse@team.dev", "password": "Pass1234!"},
    )
    old_refresh = login.cookies.get("devtrack_refresh")
    old_csrf = login.json()["csrf_token"]
    assert old_refresh is not None

    # Legitimate refresh rotates token (old_refresh becomes revoked)
    r1 = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": old_csrf})
    assert r1.status_code == 200
    new_csrf = r1.json()["csrf_token"]
    new_refresh = r1.cookies.get("devtrack_refresh")

    # Attacker replays old_refresh -> reuse detected, entire family revoked
    client.cookies.set("devtrack_refresh", old_refresh, path="/api/v1/auth")
    client.cookies.set("devtrack_csrf", old_csrf, path="/")
    replay = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": old_csrf})
    assert replay.status_code == 401
    assert replay.json()["error"]["code"] == "REFRESH_REUSE_DETECTED"

    # Even the legitimate rotated token is now revoked
    if new_refresh:
        client.cookies.set("devtrack_refresh", new_refresh, path="/api/v1/auth")
        client.cookies.set("devtrack_csrf", new_csrf, path="/")
        revoked = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": new_csrf})
        assert revoked.status_code == 401


def test_user_search_requires_min_query_and_security_headers(client: TestClient) -> None:
    user = register_user(client, "hdr@team.dev", "Pass1234!", "Header User")
    h = auth_headers(user["access_token"])

    # Empty or 1-char query rejected to prevent full directory dumping
    assert client.get("/api/v1/users/search?q=", headers=h).status_code == 422
    assert client.get("/api/v1/users/search?q=a", headers=h).status_code == 422

    # Valid query works and includes hardened headers; invalid X-Request-ID is replaced
    res = client.get(
        "/api/v1/users/search?q=hdr",
        headers={**h, "X-Request-ID": "bad\r\ninjection!"},
    )
    assert res.status_code == 200
    assert res.headers["X-Content-Type-Options"] == "nosniff"
    assert res.headers["X-Frame-Options"] == "DENY"
    assert res.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert "bad" not in res.headers["X-Request-ID"]


def test_production_config_rejects_unsafe_defaults() -> None:
    import pytest
    from pydantic import ValidationError as PydanticValidationError

    from app.core.config import DEFAULT_DEV_SECRET, Settings

    with pytest.raises(PydanticValidationError):
        Settings(app_env="production", jwt_secret_key=DEFAULT_DEV_SECRET)  # default JWT secret

    with pytest.raises(PydanticValidationError):
        Settings(
            app_env="production",
            jwt_secret_key="a-very-strong-random-production-secret-key-48b!",
            use_in_memory_db=True,
        )

    with pytest.raises(PydanticValidationError):
        Settings(
            app_env="production",
            jwt_secret_key="a-very-strong-random-production-secret-key-48b!",
            cors_origins="*",
        )

    with pytest.raises(PydanticValidationError):
        Settings(cookie_samesite="none", cookie_secure=False)


def test_overdue_filter_excludes_done_and_move_clamps_position_and_cache_invalidation(
    client: TestClient,
) -> None:
    owner = register_user(client, "edge@team.dev", "Pass1234!", "Edge Owner")
    member = register_user(client, "edgem@team.dev", "Pass1234!", "Edge Member")
    oh = auth_headers(owner["access_token"])

    ws_id = client.post("/api/v1/workspaces", headers=oh, json={"name": "Edge WS"}).json()["id"]
    client.post(
        f"/api/v1/members/workspaces/{ws_id}",
        headers=oh,
        json={"email": "edgem@team.dev", "role": "member"},
    )
    proj_id = client.post(
        "/api/v1/projects",
        headers=oh,
        json={"workspace_id": ws_id, "name": "Edge Proj"},
    ).json()["id"]
    client.post(
        f"/api/v1/members/projects/{proj_id}",
        headers=oh,
        json={"user_id": member["user"]["id"]},
    )

    # Warm project detail cache (member_count == 2)
    p_cached = client.get(f"/api/v1/projects/{proj_id}", headers=oh).json()
    assert p_cached["member_count"] == 2

    # Removing workspace member must invalidate project detail cache too
    client.delete(f"/api/v1/members/workspaces/{ws_id}/{member['user']['id']}", headers=oh)
    p_after = client.get(f"/api/v1/projects/{proj_id}", headers=oh).json()
    assert p_after["member_count"] == 1

    # Invalid status/priority query filters return 422
    assert client.get(f"/api/v1/tasks?workspace_id={ws_id}&status=bogus", headers=oh).status_code == 422
    assert client.get(f"/api/v1/tasks?workspace_id={ws_id}&priority=urgent", headers=oh).status_code == 422

    # Done task with past due_date is never returned when overdue=true&status=done
    past = (datetime.now(timezone.utc) - timedelta(days=5)).isoformat()
    t1 = client.post(
        "/api/v1/tasks",
        headers=oh,
        json={"project_id": proj_id, "title": "Old Done Task", "status": "done", "due_date": past},
    ).json()
    od = client.get(f"/api/v1/tasks?project_id={proj_id}&status=done&overdue=true", headers=oh).json()
    assert od["total"] == 0

    # Moving to position=99 clamps to actual column length (0)
    moved = client.patch(
        f"/api/v1/tasks/{t1['id']}/move",
        headers=oh,
        json={"status": "todo", "position": 99},
    ).json()
    assert moved["position"] == 0


def test_multi_tenant_task_identifiers_isolated_per_workspace(client: TestClient) -> None:
    u1 = register_user(client, "t1@team.dev", "Pass1234!", "Tenant One")
    u2 = register_user(client, "t2@team.dev", "Pass1234!", "Tenant Two")
    h1, h2 = auth_headers(u1["access_token"]), auth_headers(u2["access_token"])

    ws1 = client.post("/api/v1/workspaces", headers=h1, json={"name": "WS One"}).json()["id"]
    ws2 = client.post("/api/v1/workspaces", headers=h2, json={"name": "WS Two"}).json()["id"]
    p1 = client.post("/api/v1/projects", headers=h1, json={"workspace_id": ws1, "name": "Core", "key": "REL"}).json()["id"]
    p2 = client.post("/api/v1/projects", headers=h2, json={"workspace_id": ws2, "name": "Core", "key": "REL"}).json()["id"]

    t1 = client.post("/api/v1/tasks", headers=h1, json={"project_id": p1, "title": "Tenant 1 Task"})
    t2 = client.post("/api/v1/tasks", headers=h2, json={"project_id": p2, "title": "Tenant 2 Task"})
    assert t1.status_code == 201 and t1.json()["identifier"] == "REL-1"
    assert t2.status_code == 201 and t2.json()["identifier"] == "REL-1"


def test_expired_and_tampered_and_wrong_type_tokens_rejected(client: TestClient) -> None:
    import jwt

    from app.core.config import get_settings

    settings = get_settings()
    user = register_user(client, "jwt@team.dev", "Pass1234!", "JWT User")
    uid = user["user"]["id"]

    # 1. Expired access token
    expired_token = jwt.encode(
        {
            "sub": uid,
            "email": "jwt@team.dev",
            "type": "access",
            "iat": int((datetime.now(timezone.utc) - timedelta(hours=2)).timestamp()),
            "exp": int((datetime.now(timezone.utc) - timedelta(hours=1)).timestamp()),
        },
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )
    res_exp = client.get("/api/v1/auth/me", headers=auth_headers(expired_token))
    assert res_exp.status_code == 401
    assert res_exp.json()["error"]["code"] == "TOKEN_EXPIRED"

    # 2. Tampered signature
    tampered = user["access_token"][:-4] + "XXXX"
    res_tamp = client.get("/api/v1/auth/me", headers=auth_headers(tampered))
    assert res_tamp.status_code == 401
    assert res_tamp.json()["error"]["code"] == "INVALID_TOKEN"

    # 3. Wrong secret key
    forged = jwt.encode(
        {
            "sub": uid,
            "type": "access",
            "exp": int((datetime.now(timezone.utc) + timedelta(minutes=15)).timestamp()),
        },
        "completely-wrong-signing-secret-key-here",
        algorithm="HS256",
    )
    assert client.get("/api/v1/auth/me", headers=auth_headers(forged)).status_code == 401

    # 4. Access token submitted as refresh cookie rejected
    csrf = "csrf-test-token"
    client.cookies.set("devtrack_refresh", user["access_token"], path="/api/v1/auth")
    client.cookies.set("devtrack_csrf", csrf, path="/")
    res_wrong = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": csrf})
    assert res_wrong.status_code == 401
    assert res_wrong.json()["error"]["code"] == "INVALID_TOKEN"


def test_concurrent_task_creation_generates_unique_sequential_ids(client: TestClient) -> None:
    from concurrent.futures import ThreadPoolExecutor

    owner = register_user(client, "conc@team.dev", "Pass1234!", "Conc Owner")
    oh = auth_headers(owner["access_token"])
    ws_id = client.post("/api/v1/workspaces", headers=oh, json={"name": "Conc WS"}).json()["id"]
    proj_id = client.post(
        "/api/v1/projects",
        headers=oh,
        json={"workspace_id": ws_id, "name": "Concurrent", "key": "CONC"},
    ).json()["id"]

    def create_one(idx: int) -> str:
        res = client.post(
            "/api/v1/tasks",
            headers=oh,
            json={"project_id": proj_id, "title": f"Concurrent Task {idx}"},
        )
        assert res.status_code == 201, res.text
        return res.json()["identifier"]

    with ThreadPoolExecutor(max_workers=6) as pool:
        identifiers = list(pool.map(create_one, range(10)))

    assert len(set(identifiers)) == 10
    assert sorted(identifiers) == sorted([f"CONC-{i}" for i in range(1, 11)])


def test_cross_tenant_idor_across_all_resources(client: TestClient) -> None:
    alice = register_user(client, "alice_idor@team.dev", "Pass1234!", "Alice")
    bob = register_user(client, "bob_idor@team.dev", "Pass1234!", "Bob")
    ah, bh = auth_headers(alice["access_token"]), auth_headers(bob["access_token"])

    ws_id = client.post("/api/v1/workspaces", headers=ah, json={"name": "Alice Private"}).json()["id"]
    proj_id = client.post("/api/v1/projects", headers=ah, json={"workspace_id": ws_id, "name": "Secret Proj"}).json()["id"]
    task_id = client.post("/api/v1/tasks", headers=ah, json={"project_id": proj_id, "title": "Secret Task"}).json()["id"]
    comment_id = client.post(f"/api/v1/comments/tasks/{task_id}", headers=ah, json={"content": "Secret comment"}).json()["id"]

    # Bob must get 403 on EVERY Alice resource
    assert client.get(f"/api/v1/workspaces/{ws_id}", headers=bh).status_code == 403
    assert client.patch(f"/api/v1/workspaces/{ws_id}", headers=bh, json={"name": "Hacked"}).status_code == 403
    assert client.delete(f"/api/v1/workspaces/{ws_id}", headers=bh).status_code == 403
    assert client.get(f"/api/v1/workspaces/{ws_id}/summary", headers=bh).status_code == 403
    assert client.get(f"/api/v1/members/workspaces/{ws_id}", headers=bh).status_code == 403
    assert client.get(f"/api/v1/projects?workspace_id={ws_id}", headers=bh).status_code == 403
    assert client.get(f"/api/v1/projects/{proj_id}", headers=bh).status_code == 403
    assert client.patch(f"/api/v1/projects/{proj_id}", headers=bh, json={"name": "Hacked"}).status_code == 403
    assert client.delete(f"/api/v1/projects/{proj_id}", headers=bh).status_code == 403
    assert client.get(f"/api/v1/tasks?workspace_id={ws_id}", headers=bh).status_code == 403
    assert client.get(f"/api/v1/tasks/{task_id}", headers=bh).status_code == 403
    assert client.patch(f"/api/v1/tasks/{task_id}", headers=bh, json={"title": "Hacked"}).status_code == 403
    assert client.patch(f"/api/v1/tasks/{task_id}/move", headers=bh, json={"status": "done", "position": 0}).status_code == 403
    assert client.delete(f"/api/v1/tasks/{task_id}", headers=bh).status_code == 403
    assert client.get(f"/api/v1/comments/tasks/{task_id}", headers=bh).status_code == 403
    assert client.post(f"/api/v1/comments/tasks/{task_id}", headers=bh, json={"content": "Inject"}).status_code == 403
    assert client.patch(f"/api/v1/comments/{comment_id}", headers=bh, json={"content": "Edit"}).status_code == 403
    assert client.delete(f"/api/v1/comments/{comment_id}", headers=bh).status_code == 403
    assert client.get(f"/api/v1/activities?workspace_id={ws_id}", headers=bh).status_code == 403
    assert client.get(f"/api/v1/tasks/{task_id}/history", headers=bh).status_code == 403
    assert client.get(f"/api/v1/dashboard/overview?workspace_id={ws_id}", headers=bh).status_code == 403


def test_workspace_rbac_matrix_owner_admin_member(client: TestClient) -> None:
    owner = register_user(client, "own_m@team.dev", "Pass1234!", "Owner")
    admin = register_user(client, "adm_m@team.dev", "Pass1234!", "Admin")
    member = register_user(client, "mem_m@team.dev", "Pass1234!", "Member")
    oh, ah, mh = (
        auth_headers(owner["access_token"]),
        auth_headers(admin["access_token"]),
        auth_headers(member["access_token"]),
    )

    ws_id = client.post("/api/v1/workspaces", headers=oh, json={"name": "RBAC Matrix"}).json()["id"]
    client.post(f"/api/v1/members/workspaces/{ws_id}", headers=oh, json={"email": "adm_m@team.dev", "role": "admin"})
    client.post(f"/api/v1/members/workspaces/{ws_id}", headers=oh, json={"email": "mem_m@team.dev", "role": "member"})

    # Member cannot update workspace
    assert client.patch(f"/api/v1/workspaces/{ws_id}", headers=mh, json={"name": "No"}).status_code == 403
    # Admin CAN update workspace, CANNOT delete workspace
    assert client.patch(f"/api/v1/workspaces/{ws_id}", headers=ah, json={"name": "Renamed by Admin"}).status_code == 200
    assert client.delete(f"/api/v1/workspaces/{ws_id}", headers=ah).status_code == 403
    # Admin CAN create/delete project
    proj_id = client.post("/api/v1/projects", headers=ah, json={"workspace_id": ws_id, "name": "Admin Proj"}).json()["id"]
    assert client.delete(f"/api/v1/projects/{proj_id}", headers=ah).status_code == 200
    # Owner CAN delete workspace
    assert client.delete(f"/api/v1/workspaces/{ws_id}", headers=oh).status_code == 200


def test_redis_cache_ttl_and_dashboard_aggregation_accuracy(client: TestClient) -> None:
    from app.database.redis import redis_manager

    owner = register_user(client, "agg@team.dev", "Pass1234!", "Agg Owner")
    oh = auth_headers(owner["access_token"])
    ws_id = client.post("/api/v1/workspaces", headers=oh, json={"name": "Agg WS"}).json()["id"]
    p_id = client.post("/api/v1/projects", headers=oh, json={"workspace_id": ws_id, "name": "Agg Proj"}).json()["id"]

    past = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()
    specs = [
        ("backlog", "low", None, None),
        ("todo", "medium", past, owner["user"]["id"]),
        ("in_progress", "high", None, owner["user"]["id"]),
        ("in_review", "critical", None, None),
        ("done", "high", past, owner["user"]["id"]),
    ]
    for idx, (st, prio, due, assignee) in enumerate(specs):
        r = client.post(
            "/api/v1/tasks",
            headers=oh,
            json={
                "project_id": p_id,
                "title": f"Task {idx}",
                "status": st,
                "priority": prio,
                "due_date": due,
                "assignee_id": assignee,
            },
        )
        assert r.status_code == 201

    d1 = client.get(f"/api/v1/dashboard/overview?workspace_id={ws_id}", headers=oh).json()
    assert d1["cache_hit"] is False
    assert d1["total_tasks"] == 5
    assert d1["completed_tasks"] == 1
    assert d1["in_progress_tasks"] == 2  # in_progress + in_review
    assert d1["pending_tasks"] == 2  # backlog + todo
    assert d1["overdue_tasks"] == 1  # only the non-done past-due task
    assert d1["assigned_to_me"] == 2  # excludes done task assigned to owner
    assert sum(point["created"] for point in d1["completion_trend"]) == 5
    assert sum(point["completed"] for point in d1["completion_trend"]) == 1

    # Confirm Redis actually stored key with positive TTL
    assert redis_manager.client is not None
    cache_key = f"dashboard:{ws_id}:{owner['user']['id']}"
    ttl = redis_manager.client.ttl(cache_key)
    assert ttl > 0 and ttl <= 60

    # Second read hits cache
    d2 = client.get(f"/api/v1/dashboard/overview?workspace_id={ws_id}", headers=oh).json()
    assert d2["cache_hit"] is True

    # Project cascade delete also removes atomic sequence counter
    from app.database.mongodb import mongo_manager

    db = mongo_manager.get_db()
    assert db.counters.find_one({"_id": f"task_seq:{p_id}"}) is not None
    assert client.delete(f"/api/v1/projects/{p_id}", headers=oh).status_code == 200
    assert db.counters.find_one({"_id": f"task_seq:{p_id}"}) is None
