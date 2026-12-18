import os
import socket

from flask import Flask, jsonify

from .counter import make_counter

HOSTNAME = socket.gethostname()


def create_app(config: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.update(
        APP_VERSION=os.getenv("APP_VERSION", "1.0.0"),
        REDIS_HOST=os.getenv("REDIS_HOST"),
        REDIS_PORT=int(os.getenv("REDIS_PORT", "6379")),
        GREETING_TEMPLATE=os.getenv("GREETING_TEMPLATE", "Hello, %s!"),
    )
    if config:
        app.config.update(config)

    if "COUNTER" in app.config:
        app.extensions["counter"] = app.config["COUNTER"]
    else:
        app.extensions["counter"] = make_counter(
            app.config["REDIS_HOST"], app.config["REDIS_PORT"]
        )

    from .routes import bp

    app.register_blueprint(bp)

    @app.after_request
    def add_served_by(response):
        response.headers["X-Served-By"] = HOSTNAME
        return response

    try:
        import redis

        @app.errorhandler(redis.exceptions.RedisError)
        def storage_unavailable(err):
            return jsonify(error="storage unavailable", detail=str(err)), 503
    except ImportError:
        pass

    return app
