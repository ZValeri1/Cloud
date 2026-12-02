from flask import Blueprint, current_app, jsonify, render_template, request

from . import HOSTNAME

bp = Blueprint("main", __name__)


def _counter():
    return current_app.extensions["counter"]


@bp.get("/")
def index():
    name = request.args.get("name", "").strip() or "World"
    visits = _counter().incr("visits")
    return render_template(
        "index.html",
        name=name,
        visits=visits,
        hostname=HOSTNAME,
        backend=_counter().backend,
        version=current_app.config["APP_VERSION"],
    )


@bp.get("/greeting")
def greeting():
    name = request.args.get("name", "World")
    greeting_id = _counter().incr("greeting_id")
    return jsonify(
        id=greeting_id,
        content=current_app.config["GREETING_TEMPLATE"] % name,
    )


@bp.get("/api/info")
def info():
    counter = _counter()
    return jsonify(
        hostname=HOSTNAME,
        version=current_app.config["APP_VERSION"],
        storage=counter.backend,
        visits=counter.get("visits"),
        greetings=counter.get("greeting_id"),
    )


@bp.get("/health")
def health():
    counter = _counter()
    return jsonify(
        status="UP",
        storage=counter.backend,
        storage_status="UP" if counter.ping() else "DOWN",
    )
