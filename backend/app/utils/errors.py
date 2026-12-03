from flask import jsonify
from marshmallow import ValidationError
from werkzeug.exceptions import HTTPException


class ApiError(Exception):
    def __init__(self, message: str, status: int = 400, details=None):
        super().__init__(message)
        self.message, self.status, self.details = message, status, details


def register_error_handlers(app):
    @app.errorhandler(ApiError)
    def _api_error(err):
        body = {"error": err.message}
        if err.details:
            body["details"] = err.details
        return jsonify(body), err.status

    @app.errorhandler(ValidationError)
    def _validation(err):
        return jsonify({"error": "Please check the highlighted fields", "details": err.messages}), 422

    @app.errorhandler(HTTPException)
    def _http(err):
        return jsonify({"error": err.description}), err.code

    @app.errorhandler(Exception)
    def _unexpected(err):
        app.logger.exception("Unhandled error")
        from ..extensions import db
        db.session.rollback()
        return jsonify({"error": "Something went wrong. Nothing was saved."}), 500
