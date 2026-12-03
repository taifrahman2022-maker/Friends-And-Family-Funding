"""Friends And Family Funding — Flask application factory."""
from datetime import date, datetime
from decimal import Decimal


def create_app(config_object=None):
    # Imports live inside the factory so the pure finance logic can be imported and
    # unit-tested without Flask extensions installed.
    from flask import Flask, jsonify
    from flask.json.provider import DefaultJSONProvider
    from flask_cors import CORS

    from .config import Config
    from .extensions import db, migrate
    from .utils.errors import register_error_handlers

    class JSONProvider(DefaultJSONProvider):
        sort_keys = False

        @staticmethod
        def default(o):
            if isinstance(o, Decimal):
                return f"{o:.2f}"  # money always travels as a 2-place string, never a float
            if isinstance(o, (datetime, date)):
                return o.isoformat()
            return DefaultJSONProvider.default(o)

    app = Flask(__name__)
    app.json = JSONProvider(app)
    app.config.from_object(config_object or Config)

    if not app.config.get("TESTING") and len(app.config["SECRET_KEY"]) < 32:
        raise RuntimeError("Set SECRET_KEY to a random value of at least 32 characters (see .env.example)")

    db.init_app(app)
    migrate.init_app(app, db)
    CORS(app, resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}})
    register_error_handlers(app)

    from . import models  # noqa: F401  (register tables)
    from .routes import (admin, auth, collection, documents, investments, ledger, meetings, members,
                         notifications, payments, proposals, reports, settings)
    for module in (auth, members, payments, ledger, reports, admin, proposals, investments,
                   documents, meetings, notifications, collection, settings):
        app.register_blueprint(module.bp)

    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok"})

    @app.after_request
    def security_headers(resp):
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Referrer-Policy", "no-referrer")
        resp.headers.setdefault("Cache-Control", "no-store")
        return resp

    from .cli import register_cli
    register_cli(app)
    return app
