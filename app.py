"""TaskFlow: a shared task board backed by MySQL on AWS RDS."""
import os
from datetime import datetime, timezone
from pathlib import Path

import click
from flask import Flask, jsonify, render_template, request
from flask_sqlalchemy import SQLAlchemy
from prometheus_client import CONTENT_TYPE_LATEST, Counter, generate_latest
from sqlalchemy import URL, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.exceptions import BadRequest, HTTPException

db = SQLAlchemy()
REQUESTS = Counter("taskflow_http_requests_total", "HTTP requests", ["method", "endpoint"])


class Task(db.Model):
    # Keep the original table and columns so existing task data still works.
    __tablename__ = "task"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    completed = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    def as_dict(self):
        created = self.created_at
        if created and created.tzinfo is None:
            created = created.replace(tzinfo=timezone.utc)
        return {"id": self.id, "title": self.title, "completed": self.completed,
                "created_at": created.isoformat() if created else None}


def database_settings():
    """URL.create handles passwords containing @, /, #, or other symbols."""
    supplied = os.getenv("DATABASE_URL")
    url = make_url(supplied) if supplied else URL.create(
        "mysql+pymysql", username=os.getenv("DB_USER", "taskflow"),
        password=os.getenv("DB_PASSWORD", ""), host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "3306")), database=os.getenv("DB_NAME", "taskflow"))
    options = {"pool_pre_ping": True, "pool_recycle": 300}
    if url.get_backend_name() == "mysql":
        url = url.set(drivername="mysql+pymysql").update_query_dict(
            {"charset": url.query.get("charset", "utf8mb4")})
        options["connect_args"] = {
            "connect_timeout": 5, "read_timeout": 10, "write_timeout": 10,
            "ssl_ca": os.getenv("DB_SSL_CA") or str(Path(__file__).resolve().parent / "certs/global-bundle.pem"),
            "ssl_verify_cert": True, "ssl_verify_identity": True,
        }
    elif url.get_backend_name() != "sqlite":
        raise ValueError("Use mysql+pymysql for RDS, or sqlite for local tests.")
    return url, options


def initialize_database(engine):
    """MySQL DDL commits implicitly, so use a connection-scoped named lock."""
    with engine.connect() as connection:
        locked = False
        if connection.dialect.name == "mysql":
            locked = connection.scalar(text("SELECT GET_LOCK(:name, 5)"),
                                       {"name": "taskflow-init-db"}) == 1
            if not locked:
                raise click.ClickException("Database setup is busy. Try again shortly.")
        try:
            db.metadata.create_all(bind=connection)
            connection.commit()
        finally:
            if locked:
                try:
                    connection.rollback()
                    connection.execute(text("SELECT RELEASE_LOCK(:name)"), {"name": "taskflow-init-db"})
                    connection.commit()
                except SQLAlchemyError:
                    # Never return a connection holding the lock to the pool.
                    connection.invalidate()
                    raise


def create_app(test_config=None):
    app = Flask(__name__)
    url, options = database_settings()
    app.config.update(SQLALCHEMY_DATABASE_URI=url, SQLALCHEMY_ENGINE_OPTIONS=options,
                      SQLALCHEMY_TRACK_MODIFICATIONS=False, MAX_CONTENT_LENGTH=8192)
    if test_config:
        app.config.update(test_config)
    db.init_app(app)

    @app.cli.command("init-db")
    def init_db():
        """Create the table. The MySQL lock allows concurrent pod starts."""
        initialize_database(db.engine)
        click.echo("TaskFlow database is ready.")

    @app.before_request
    def count_request():
        REQUESTS.labels(request.method, request.endpoint or "unknown").inc()
        if request.method in {"POST", "PATCH", "DELETE"}:
            if request.headers.get("Sec-Fetch-Site") == "cross-site":
                raise BadRequest("Open TaskFlow in the same browser tab to change tasks.")
            if request.method != "DELETE" and not request.is_json:
                raise BadRequest("Send a JSON body with Content-Type: application/json.")

    @app.after_request
    def response_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self'; "
            "img-src 'self' data:; connect-src 'self'; object-src 'none'; "
            "base-uri 'self'; frame-ancestors 'none'; form-action 'self'")
        if request.path.startswith("/tasks"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.errorhandler(HTTPException)
    def http_error(error):
        return jsonify(error=error.description), error.code

    @app.errorhandler(SQLAlchemyError)
    def database_error(_error):
        db.session.rollback()
        # Driver exceptions may contain connection details; do not log them.
        app.logger.error("TaskFlow database request failed. Check DB settings and network access.")
        return jsonify(error="The database is not ready. Please try again soon."), 503

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/healthz")
    def health():
        return jsonify(status="ok", application="taskflow")

    @app.get("/readyz")
    def readiness():
        try:
            db.session.execute(select(Task.id).limit(1))
            return jsonify(status="ready", database="connected")
        except SQLAlchemyError:
            db.session.rollback()
            return jsonify(status="not-ready"), 503

    def read_body(creating=False):
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            raise BadRequest("Send a JSON object.")
        if set(body) - {"title", "completed"}:
            raise BadRequest("Only title and completed can be changed.")
        if creating or "title" in body:
            title = body.get("title")
            if not isinstance(title, str) or not 1 <= len(title.strip()) <= 200:
                raise BadRequest("Title must be text with 1 to 200 characters.")
            body["title"] = title.strip()
        if "completed" in body and type(body["completed"]) is not bool:
            raise BadRequest("Completed must be true or false.")
        if not body:
            raise BadRequest("Send a title or completed value.")
        return body

    @app.get("/tasks")
    def list_tasks():
        return jsonify([t.as_dict() for t in db.session.scalars(select(Task).order_by(Task.id.desc()))])

    @app.post("/tasks")
    def create_task():
        task = Task(**read_body(creating=True))
        db.session.add(task)
        db.session.commit()
        return jsonify(task.as_dict()), 201

    @app.patch("/tasks/<int:task_id>")
    def update_task(task_id):
        body = read_body()
        task = db.get_or_404(Task, task_id, description="Task was not found.")
        for name, value in body.items():
            setattr(task, name, value)
        db.session.commit()
        return jsonify(task.as_dict())

    @app.delete("/tasks/<int:task_id>")
    def delete_task(task_id):
        task = db.get_or_404(Task, task_id, description="Task was not found.")
        db.session.delete(task)
        db.session.commit()
        return "", 204

    @app.get("/metrics")
    def metrics():
        return generate_latest(), 200, {"Content-Type": CONTENT_TYPE_LATEST}

    return app


# No database connection or table creation during import or container build.
app = create_app()
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")))
