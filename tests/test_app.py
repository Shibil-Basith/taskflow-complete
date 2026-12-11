import pytest
from app import create_app, database_settings, db

@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'test.db'}")
    application = create_app()
    application.config.update(TESTING=True)
    with application.app_context():
        db.create_all()
    with application.test_client() as test_client:
        yield test_client
    with application.app_context():
        db.drop_all()
        db.session.remove()
        db.engine.dispose()

def test_health(client):
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json["status"] == "ok"

def test_task_crud(client):
    created = client.post("/tasks", json={"title": "Finish project"})
    assert created.status_code == 201
    task_id = created.json["id"]
    assert len(client.get("/tasks").json) == 1
    updated = client.patch(f"/tasks/{task_id}", json={"completed": True})
    assert updated.json["completed"] is True
    assert client.delete(f"/tasks/{task_id}").status_code == 204


def test_web_page_and_assets(client):
    page = client.get("/")
    assert page.status_code == 200
    assert b"TaskFlow" in page.data
    assert b'id="add-form"' in page.data
    for asset in ["app.js", "style.css", "favicon.svg"]:
        assert client.get(f"/static/{asset}").status_code == 200
    assert "script-src 'self'" in page.headers["Content-Security-Policy"]


@pytest.mark.parametrize("body", [None, [], {}, {"title": " "}, {"title": None},
    {"title": 23}, {"title": "x" * 201}, {"title": "ok", "completed": "false"},
    {"title": "ok", "unknown": "value"}])
def test_invalid_task_rejected(client, body):
    response = client.post("/tasks", json=body, content_type="application/json")
    assert response.status_code == 400
    assert "error" in response.json
    assert client.get("/tasks").json == []


def test_edit_validation_does_not_partly_save(client):
    task = client.post("/tasks", json={"title": "Original"}).json
    response = client.patch(f"/tasks/{task['id']}", json={"title": "Changed", "completed": "false"})
    assert response.status_code == 400
    assert client.get("/tasks").json[0]["title"] == "Original"
    assert client.patch(f"/tasks/{task['id']}", json={}).status_code == 400


def test_title_trim_boolean_and_missing_task(client):
    task = client.post("/tasks", json={"title": "  Plan the project  ", "completed": True}).json
    assert task["title"] == "Plan the project"
    assert task["completed"] is True
    assert task["created_at"].endswith("+00:00")
    response = client.patch(f"/tasks/{task['id']}", json={"title": "New plan", "completed": False})
    assert response.json["title"] == "New plan"
    assert response.json["completed"] is False
    assert client.patch("/tasks/99999", json={"title": "Missing"}).status_code == 404
    assert client.delete("/tasks/99999").status_code == 404


def test_ready_and_metrics(client):
    assert client.get("/readyz").status_code == 200
    metrics = client.get("/metrics")
    assert metrics.status_code == 200
    assert b"taskflow_http_requests_total" in metrics.data


def test_database_outage_does_not_stop_liveness(client):
    with client.application.app_context():
        db.drop_all()
    assert client.get("/healthz").status_code == 200
    assert client.get("/readyz").status_code == 503
    response = client.get("/tasks")
    assert response.status_code == 503
    assert "sqlite" not in response.json["error"]


def test_json_only_and_cross_site_writes(client):
    assert client.post("/tasks", data={"title": "Form"}).status_code == 400
    assert client.post("/tasks", json={"title": "Cross site"},
                       headers={"Sec-Fetch-Site": "cross-site"}).status_code == 400
    assert client.post("/tasks", json={"title": "x" * 9000}).status_code == 413


def test_init_is_idempotent_and_data_survives_new_app(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'persistent.db'}")
    first = create_app({"TESTING": True})
    runner = first.test_cli_runner()
    assert runner.invoke(args=["init-db"]).exit_code == 0
    assert first.test_client().post("/tasks", json={"title": "Keep me"}).status_code == 201
    assert runner.invoke(args=["init-db"]).exit_code == 0
    second = create_app({"TESTING": True})
    assert second.test_client().get("/tasks").json[0]["title"] == "Keep me"
    with first.app_context():
        db.engine.dispose()
    with second.app_context():
        db.engine.dispose()


def test_rds_password_and_no_ssl(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("DB_USER", raising=False)
    monkeypatch.setenv("DB_PASSWORD", "a@b/c:#%?")
    url, options = database_settings()
    assert url.password == "a@b/c:#%?"
    assert url.username == "admin"
    assert url.drivername == "mysql+pymysql"
    assert url.port == 3306
    assert url.query["charset"] == "utf8mb4"
    assert options["connect_args"]["ssl_disabled"] is True
    assert "ssl_ca" not in options["connect_args"]


def test_database_url_takes_priority(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "mysql+pymysql://test:password@db:3307/tasks")
    monkeypatch.setenv("DB_HOST", "ignored")
    url, options = database_settings()
    assert url.host == "db"
    assert url.port == 3307
    assert url.database == "tasks"
    assert options["connect_args"]["ssl_disabled"] is True


def test_legacy_ssl_settings_do_not_enable_tls(monkeypatch):
    from sqlalchemy import create_engine
    import pymysql

    monkeypatch.setenv("DATABASE_URL", "mysql+pymysql://admin:password@localhost/taskflow?ssl_ca=missing.pem")
    monkeypatch.setenv("DB_SSL_CA", "missing.pem")
    url, options = database_settings()
    engine = create_engine(url, **options)
    args, kwargs = engine.dialect.create_connect_args(url)
    kwargs.update(options["connect_args"])
    connection = pymysql.connect(*args, **kwargs, defer_connect=True)
    assert connection.ssl is False
    connection.close()
    engine.dispose()
