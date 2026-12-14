def test_create_task_rejects_unknown_fields(client):
    response = client.post(
        "/api/v1/tasks",
        json={"title": "Ship API", "unexpected": "silently ignored before"},
    )

    assert response.status_code == 422


def test_update_task_rejects_unknown_fields(client):
    task = client.post("/api/v1/tasks", json={"title": "Initial"}).json()
    response = client.patch(
        f"/api/v1/tasks/{task['id']}",
        json={"unexpected": "typo"},
    )

    assert response.status_code == 422


def test_health_check(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_create_and_get_task(client):
    response = client.post("/api/v1/tasks", json={"title": "Ship API", "priority": 4})
    assert response.status_code == 201
    task = response.json()
    assert task["title"] == "Ship API"
    assert task["priority"] == 4
    assert client.get(f"/api/v1/tasks/{task['id']}").json()["id"] == task["id"]


def test_create_task_trims_title(client):
    response = client.post("/api/v1/tasks", json={"title": "  Ship API  "})
    assert response.status_code == 201
    assert response.json()["title"] == "Ship API"


def test_create_task_rejects_whitespace_title(client):
    response = client.post("/api/v1/tasks", json={"title": "   "})
    assert response.status_code == 422


def test_list_tasks_filters_status(client):
    client.post("/api/v1/tasks", json={"title": "Pending"})
    client.post("/api/v1/tasks", json={"title": "Done", "status": "completed"})
    body = client.get("/api/v1/tasks?status=completed").json()
    assert body["total"] == 1
    assert body["items"][0]["status"] == "completed"


def test_list_tasks_paginates_with_stable_order(client):
    for title in ("First", "Second", "Third"):
        response = client.post("/api/v1/tasks", json={"title": title})
        assert response.status_code == 201

    first_page = client.get("/api/v1/tasks?page=1&page_size=2").json()
    second_page = client.get("/api/v1/tasks?page=2&page_size=2").json()

    assert first_page["total"] == 3
    assert [item["title"] for item in first_page["items"]] == ["Third", "Second"]
    assert [item["title"] for item in second_page["items"]] == ["First"]


def test_list_tasks_rejects_invalid_pagination(client):
    assert client.get("/api/v1/tasks?page=0").status_code == 422
    assert client.get("/api/v1/tasks?page_size=101").status_code == 422


def test_update_task(client):
    task = client.post("/api/v1/tasks", json={"title": "Initial"}).json()
    response = client.patch(
        f"/api/v1/tasks/{task['id']}",
        json={"title": "Updated", "status": "in_progress"},
    )
    assert response.status_code == 200
    assert response.json()["title"] == "Updated"


def test_update_task_can_clear_description(client):
    task = client.post(
        "/api/v1/tasks",
        json={"title": "Initial", "description": "Details"},
    ).json()

    response = client.patch(
        f"/api/v1/tasks/{task['id']}",
        json={"description": None},
    )

    assert response.status_code == 200
    assert response.json()["description"] is None


def test_update_task_rejects_empty_patch(client):
    task = client.post("/api/v1/tasks", json={"title": "Initial"}).json()
    response = client.patch(f"/api/v1/tasks/{task['id']}", json={})
    assert response.status_code == 422


def test_update_task_rejects_null_required_fields(client):
    task = client.post("/api/v1/tasks", json={"title": "Initial"}).json()
    for field in ("title", "status", "priority"):
        response = client.patch(f"/api/v1/tasks/{task['id']}", json={field: None})
        assert response.status_code == 422


def test_update_task_rejects_whitespace_title(client):
    task = client.post("/api/v1/tasks", json={"title": "Initial"}).json()
    response = client.patch(f"/api/v1/tasks/{task['id']}", json={"title": "   "})
    assert response.status_code == 422


def test_delete_task(client):
    task = client.post("/api/v1/tasks", json={"title": "Delete me"}).json()
    assert client.delete(f"/api/v1/tasks/{task['id']}").status_code == 204
    assert client.get(f"/api/v1/tasks/{task['id']}").status_code == 404


def test_invalid_priority_is_rejected(client):
    assert client.post(
        "/api/v1/tasks", json={"title": "Bad", "priority": 9}
    ).status_code == 422


def test_missing_task_returns_404(client):
    assert client.get("/api/v1/tasks/999").status_code == 404



def test_task_priority_rejects_boolean_and_float_values(client):
    for invalid_priority in (True, 2.0, 2.5):
        response = client.post(
            "/api/v1/tasks",
            json={"title": "Strict priority", "priority": invalid_priority},
        )
        assert response.status_code == 422

    task = client.post("/api/v1/tasks", json={"title": "Patch priority"}).json()
    for invalid_priority in (True, 2.0):
        response = client.patch(
            f"/api/v1/tasks/{task['id']}",
            json={"priority": invalid_priority},
        )
        assert response.status_code == 422

    unchanged = client.get(f"/api/v1/tasks/{task['id']}").json()
    assert unchanged["priority"] == 3


def test_task_ownership_isolation_between_users(client):
    own_task = client.post(
        "/api/v1/tasks", json={"title": "Private task for owner"}
    ).json()
    assert own_task["user_id"] > 0

    registration = client.post(
        "/api/v1/auth/register",
        json={"email": "second-user@example.com", "password": "another-secure-password"},
    )
    assert registration.status_code == 201

    second_login = client.post(
        "/api/v1/auth/login",
        json={"email": "second-user@example.com", "password": "another-secure-password"},
    )
    assert second_login.status_code == 200
    second_token = second_login.json()["access_token"]

    client.headers["Authorization"] = f"Bearer {second_token}"
    second_task = client.post(
        "/api/v1/tasks", json={"title": "Private task for second user"}
    ).json()

    assert second_task["user_id"] != own_task["user_id"]
    own_list_for_second_user = client.get("/api/v1/tasks").json()
    assert own_list_for_second_user["total"] == 1
    assert [item["id"] for item in own_list_for_second_user["items"]] == [
        second_task["id"]
    ]

    assert client.get(f"/api/v1/tasks/{own_task['id']}").status_code == 404
    assert client.patch(
        f"/api/v1/tasks/{own_task['id']}", json={"title": "Unauthorized change"}
    ).status_code == 404
    assert client.delete(f"/api/v1/tasks/{own_task['id']}").status_code == 404

    # Switching back to the owner proves that failed cross-account operations
    # did not modify or delete the original record.
    owner_login = client.post(
        "/api/v1/auth/login",
        json={"email": "owner@example.com", "password": "correct-horse-battery"},
    )
    assert owner_login.status_code == 200
    client.headers["Authorization"] = f"Bearer {owner_login.json()['access_token']}"

    still_private = client.get(f"/api/v1/tasks/{own_task['id']}")
    assert still_private.status_code == 200
    assert still_private.json()["title"] == "Private task for owner"


def test_task_creation_cannot_override_authenticated_owner(client):
    registration = client.post(
        "/api/v1/auth/register",
        json={"email": "second-owner@example.com", "password": "another-secure-password"},
    )
    assert registration.status_code == 201

    response = client.post(
        "/api/v1/tasks",
        json={"title": "Attempted owner spoofing", "user_id": registration.json()["id"]},
    )

    assert response.status_code == 422
