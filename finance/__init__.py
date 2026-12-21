import os
import secrets
from pathlib import Path

def create_app(config=None):
    from flask import Flask

    from . import db
    from .demo import register_demo
    from .views import ui

    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        DATABASE=Path(app.instance_path) / "finance.sqlite3",
        SECRET_KEY=os.environ.get("FINANCE_SECRET_KEY") or secrets.token_hex(32),
        MAX_CONTENT_LENGTH=64 * 1024,
        SESSION_COOKIE_SAMESITE="Strict",
        TRUSTED_HOSTS=["127.0.0.1", "localhost"],
    )
    if config is not None:
        app.config.update(config)
    Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)
    app.teardown_appcontext(db.close)
    app.register_blueprint(ui)
    register_demo(app)
    with app.app_context():
        db.initialize()
    return app
