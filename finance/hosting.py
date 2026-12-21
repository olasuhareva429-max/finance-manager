"""Create the public teaching demo served by a production WSGI server."""

import os
from pathlib import Path

from werkzeug.exceptions import SecurityError

from . import create_app
from .db import connection
from .demo import seed_demo
from .views import today


def create_hosted_app():
    secret = os.environ.get("FINANCE_SECRET_KEY")
    hostname = os.environ.get("FINANCE_PUBLIC_HOST") or os.environ.get("RENDER_EXTERNAL_HOSTNAME")
    if not secret:
        raise RuntimeError("Set FINANCE_SECRET_KEY before starting the public demo.")
    if not hostname:
        raise RuntimeError("Set FINANCE_PUBLIC_HOST or RENDER_EXTERNAL_HOSTNAME before starting the public demo.")

    config = {
        "SECRET_KEY": secret,
        "TRUSTED_HOSTS": ["127.0.0.1", "localhost", hostname],
        "SESSION_COOKIE_SECURE": True,
        "PUBLIC_DEMO": True,
    }
    database_path = os.environ.get("FINANCE_DATABASE")
    if database_path:
        config["DATABASE"] = Path(database_path)
    app = create_app(config)
    # A rejected hostname has no URL adapter for rendering our HTML error page.
    app.register_error_handler(SecurityError, lambda error: error.get_response())
    if os.environ.get("FINANCE_SEED_DEMO") == "1":
        with app.app_context():
            seed_demo(connection(), today())
    return app
