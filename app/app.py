import os
from time import perf_counter

import psycopg2
from dotenv import load_dotenv
from flask import Flask, Response, abort, current_app, jsonify, request
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

from app.db import get_connection, initialize_schema
from app.routes import pages

HTTP_REQUESTS = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ("method", "endpoint", "status"),
)
HTTP_REQUEST_DURATION = Histogram(
    "http_request_duration_seconds",
    "HTTP request duration in seconds",
    ("method", "endpoint"),
)


def create_app():
    load_dotenv()
    app = Flask(__name__)
    app.register_blueprint(pages)
    app.extensions["schema_initialized"] = False

    @app.before_request
    def start_request_timer():
        request.start_time = perf_counter()

    @app.after_request
    def record_request_metrics(response):
        endpoint = request.endpoint or "unknown"
        HTTP_REQUESTS.labels(request.method, endpoint, str(response.status_code)).inc()
        HTTP_REQUEST_DURATION.labels(request.method, endpoint).observe(
            perf_counter() - request.start_time
        )
        return response

    @app.get("/health")
    def health():
        if (
            os.getenv("DB_AUTO_INIT_SCHEMA", "").lower() == "true"
            and not current_app.extensions["schema_initialized"]
        ):
            try:
                initialize_schema()
            except psycopg2.Error:
                current_app.logger.warning("Health check could not initialize the database schema.")
                return jsonify(status="unhealthy"), 503
            current_app.extensions["schema_initialized"] = True

        connection = None
        try:
            connection = get_connection()
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
        except psycopg2.Error:
            current_app.logger.warning("Health check database query failed.")
            return jsonify(status="unhealthy"), 503
        finally:
            if connection is not None:
                connection.close()

        return jsonify(status="healthy")

    @app.get("/metrics")
    def metrics():
        if os.getenv("METRICS_ENABLED", "").lower() != "true":
            abort(404)
        return Response(generate_latest(), content_type=CONTENT_TYPE_LATEST)

    return app


app = create_app()


if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
