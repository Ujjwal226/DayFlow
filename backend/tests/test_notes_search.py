from app.core.security import create_access_token, hash_password
from app.models.user import User


def _make_user(db_session, email: str) -> User:
    u = User(
        email=email,
        display_name=email.split("@")[0],
        hashed_password=hash_password("Password123!"),
        is_active=True,
        is_verified=True,
    )
    db_session.add(u)
    db_session.commit()
    db_session.refresh(u)
    return u


def test_note_search_matches_title_and_body_case_insensitive_and_isolated(client, db_session):
    user_a = _make_user(db_session, "notes_a@example.com")
    user_b = _make_user(db_session, "notes_b@example.com")
    headers_a = {"Authorization": f"Bearer {create_access_token(user_id=user_a.id)}"}
    headers_b = {"Authorization": f"Bearer {create_access_token(user_id=user_b.id)}"}

    n1 = client.post("/api/v1/notes", json={"title": "Alpha Title", "content": "Ordinary body"}, headers=headers_a)
    n2 = client.post("/api/v1/notes", json={"title": "Second Note", "content": "Contains SecretKeyword in body"}, headers=headers_a)
    n_b = client.post("/api/v1/notes", json={"title": "User B Note", "content": "SecretKeyword belongs to B"}, headers=headers_b)
    assert n1.status_code == 201 and n2.status_code == 201 and n_b.status_code == 201

    # Search by title
    res_title = client.get("/api/v1/notes?search=alpha", headers=headers_a)
    assert res_title.status_code == 200
    assert [i["title"] for i in res_title.json()["items"]] == ["Alpha Title"]

    # Search by body (case-insensitive) and isolated from User B
    res_body = client.get("/api/v1/notes?search=secretkeyword", headers=headers_a)
    assert res_body.status_code == 200
    assert [i["title"] for i in res_body.json()["items"]] == ["Second Note"]

    # Empty search returns both of User A's notes
    res_empty = client.get("/api/v1/notes?search=", headers=headers_a)
    assert res_empty.status_code == 200
    assert len(res_empty.json()["items"]) == 2
