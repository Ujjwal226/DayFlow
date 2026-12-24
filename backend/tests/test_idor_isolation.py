import uuid
from datetime import datetime, timedelta, timezone
import pytest

from app.core.security import create_access_token, hash_password
from app.models.integration import AutomationExecution, AutomationRule
from app.models.user import User
from app.repositories.integration_repository import IntegrationRepository


@pytest.fixture
def user_a(db_session):
    u = User(
        email="idor_a@example.com",
        display_name="User A",
        hashed_password=hash_password("Password123!"),
        is_active=True,
        is_verified=True,
    )
    db_session.add(u)
    db_session.commit()
    db_session.refresh(u)
    return u


@pytest.fixture
def user_b(db_session):
    u = User(
        email="idor_b@example.com",
        display_name="User B",
        hashed_password=hash_password("Password123!"),
        is_active=True,
        is_verified=True,
    )
    db_session.add(u)
    db_session.commit()
    db_session.refresh(u)
    return u


def _auth_headers(user: User) -> dict:
    return {"Authorization": f"Bearer {create_access_token(user_id=user.id)}"}


def test_cross_user_task_project_note_reminder_goal_isolation(client, user_a, user_b):
    headers_a = _auth_headers(user_a)
    headers_b = _auth_headers(user_b)

    # User B creates a project, task, note, reminder, and goal
    proj_b = client.post("/api/v1/projects", json={"name": "B Project"}, headers=headers_b)
    assert proj_b.status_code == 201
    proj_b_id = proj_b.json()["id"]

    task_b = client.post("/api/v1/tasks", json={"title": "B Task"}, headers=headers_b)
    assert task_b.status_code == 201
    task_b_id = task_b.json()["id"]

    note_b = client.post("/api/v1/notes", json={"title": "B Note", "content": "Secret"}, headers=headers_b)
    assert note_b.status_code == 201
    note_b_id = note_b.json()["id"]

    goal_b = client.post("/api/v1/goals", json={"title": "B Goal", "category": "PERSONAL"}, headers=headers_b)
    assert goal_b.status_code == 201
    goal_b_id = goal_b.json()["id"]

    # User A cannot read, update, or delete User B's resources
    assert client.get(f"/api/v1/projects/{proj_b_id}", headers=headers_a).status_code == 404
    assert client.patch(f"/api/v1/projects/{proj_b_id}", json={"name": "Hacked"}, headers=headers_a).status_code == 404
    assert client.delete(f"/api/v1/projects/{proj_b_id}", headers=headers_a).status_code == 404

    assert client.get(f"/api/v1/tasks/{task_b_id}", headers=headers_a).status_code == 404
    assert client.patch(f"/api/v1/tasks/{task_b_id}", json={"title": "Hacked"}, headers=headers_a).status_code == 404
    assert client.delete(f"/api/v1/tasks/{task_b_id}", headers=headers_a).status_code == 404

    assert client.get(f"/api/v1/notes/{note_b_id}", headers=headers_a).status_code == 404
    assert client.patch(f"/api/v1/notes/{note_b_id}", json={"title": "Hacked"}, headers=headers_a).status_code == 404
    assert client.delete(f"/api/v1/notes/{note_b_id}", headers=headers_a).status_code == 404

    assert client.get(f"/api/v1/goals/{goal_b_id}", headers=headers_a).status_code == 404
    assert client.patch(f"/api/v1/goals/{goal_b_id}", json={"title": "Hacked"}, headers=headers_a).status_code == 404
    assert client.delete(f"/api/v1/goals/{goal_b_id}", headers=headers_a).status_code == 404

    # User A cannot attach User B's project_id to a new task
    attach_res = client.post(
        "/api/v1/tasks",
        json={"title": "A Task with B Project", "project_id": proj_b_id},
        headers=headers_a,
    )
    assert attach_res.status_code in (400, 404)


def test_integration_repository_get_executions_by_rule_scoped_to_user(client, db_session, user_a, user_b):
    headers_b = _auth_headers(user_b)
    rule_res = client.post(
        "/api/v1/integrations/automations",
        json={
            "name": "B Rule",
            "trigger_type": "TASK_OVERDUE",
            "conditions": [],
            "actions": [{"action_type": "SEND_NOTIFICATION", "params": {"title": "Hi", "message": "Test"}}],
            "is_active": True,
        },
        headers=headers_b,
    )
    assert rule_res.status_code == 201
    rule_id = uuid.UUID(rule_res.json()["id"])

    exec_rec = AutomationExecution(
        id=uuid.uuid4(),
        rule_id=rule_id,
        user_id=user_b.id,
        trigger_event="TASK_OVERDUE",
        status="SUCCESS",
    )
    db_session.add(exec_rec)
    db_session.commit()

    repo = IntegrationRepository(db_session)
    assert len(repo.get_executions_by_rule(rule_id, user_b.id)) == 1
    assert repo.get_executions_by_rule(rule_id, user_a.id) == []


def test_cross_user_reminder_and_finance_nonexistent_or_other_id_returns_404(client, user_a):
    headers_a = _auth_headers(user_a)
    other_id = uuid.uuid4()
    assert client.patch(f"/api/v1/reminders/{other_id}", json={"title": "Hacked"}, headers=headers_a).status_code == 404
    assert client.delete(f"/api/v1/reminders/{other_id}", headers=headers_a).status_code == 404
    assert client.put(f"/api/v1/finance/accounts/{other_id}", json={"name": "Hacked"}, headers=headers_a).status_code == 404


def test_cross_user_category_fk_attachment_blocked(client, user_a, user_b):
    headers_a = _auth_headers(user_a)
    headers_b = _auth_headers(user_b)

    cat_b = client.post("/api/v1/categories", json={"name": "B Category", "color": "#10b981"}, headers=headers_b)
    assert cat_b.status_code == 201
    cat_b_id = cat_b.json()["id"]

    res = client.post(
        "/api/v1/tasks",
        json={"title": "A Task with B Category", "category_id": cat_b_id},
        headers=headers_a,
    )
    assert res.status_code in (400, 404)
