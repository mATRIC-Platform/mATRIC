def test_app_imports_and_serves_openapi(client):
    response = client.get("/api/v1/openapi.json")
    assert response.status_code == 200
    assert response.json()["info"]["title"] == "mATRIC API"


def test_database_fixture_is_empty_and_writable(db_manager, make_user):
    assert db_manager.get_all_users() == []
    make_user()
    assert len(db_manager.get_all_users()) == 1


def test_authentication_returns_a_token(client, make_user, auth_headers):
    credentials = make_user()
    headers = auth_headers(credentials)
    response = client.get("/api/v1/users/me", headers=headers)
    assert response.status_code == 200
    assert response.json()["username"] == credentials["username"]
