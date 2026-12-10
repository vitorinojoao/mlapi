"""app"""

import os
import logging
import atexit

from flask import Flask, request, jsonify
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix

from src.utils.feature_encoder import FeatureEncoder
from src.utils.model_wrapper import ModelWrapper
from src.utils.utils import read_secret_file, read_env_list

from src.adapters.db_auth_adapter import DBAuthAdapter
from src.adapters.db_data_adapter import DBDataAdapter

from src.security import create_security

from src.blueprints.auth_admin_blueprint import register_auth_admin_blueprint
from src.blueprints.model_blueprint import register_model_blueprint
from src.blueprints.tasks_blueprint import register_tasks_blueprint
from src.blueprints.tasks_manager_blueprint import register_tasks_manager_blueprint

## ----------------------------------------


def create_app():
    ## Main function that is called by the entrypoint "run-app.py"
    logging.warning("entrypoint")

    ## ----------------------------------------

    redis_uri = f"{os.environ["CACHE_URI_DRIVER"]}://:{read_secret_file("CACHE_PASSWORD_FILE")}@{os.environ["CACHE_HOST"]}:{os.environ["CACHE_PORT"]}/0"
    db_auth_uri = (
        f"{os.environ["DB_AUTH_URI_DRIVER"]}://{os.environ["DB_AUTH_USER"]}:{read_secret_file("DB_AUTH_PASSWORD_FILE")}@{os.environ["DB_HOST"]}:{os.environ["DB_PORT"]}/{os.environ["DB_AUTH_NAME"]}",
    )

    app = Flask(__name__)

    app.config.update(
        DEBUG=False,
        PROPAGATE_EXCEPTIONS=False,
        SECRET_KEY=read_secret_file("SECURITY_SECRET_KEY_FILE"),
        SECURITY_PASSWORD_SALT=read_secret_file("SECURITY_PASSWORD_SALT_FILE"),
        # API-only: no session/basic authentication and no form-oriented features.
        # SECURITY_API_ENABLED=True,
        # SECURITY_API_ENABLED_METHODS=["token"],
        SECURITY_URL_PREFIX="/auth",
        SECURITY_REGISTERABLE=False,
        SECURITY_RECOVERABLE=False,
        SECURITY_CONFIRMABLE=False,
        SECURITY_CHANGEABLE=False,
        SECURITY_UNIFIED_SIGNIN=False,
        SECURITY_TRACKABLE=True,
        SECURITY_SEND_REGISTER_EMAIL=False,
        SECURITY_SEND_PASSWORD_CHANGE_EMAIL=False,
        SECURITY_SEND_PASSWORD_RESET_NOTICE_EMAIL=False,
        SECURITY_JSON=True,
        SECURITY_PASSWORD_HASH="argon2",
        SECURITY_PASSWORD_LENGTH_MIN=int(
            os.getenv("SECURITY_PASSWORD_LENGTH_MIN", "14")
        ),
        SECURITY_PASSWORD_COMPLEXITY_CHECKER="zxcvbn",
        SECURITY_ZXCVBN_MINIMUM_SCORE=int(
            os.getenv("SECURITY_ZXCVBN_MINIMUM_SCORE", "3")
        ),
        SECURITY_TOKEN_MAX_AGE=int(os.getenv("SECURITY_TOKEN_TTL", "3600")),
        SECURITY_TOKEN_AUTHENTICATION_ENABLED=True,
        SECURITY_SESSION_AUTHENTICATION_ENABLED=False,
        SECURITY_BASIC_AUTHENTICATION_ENABLED=False,
        SECURITY_BACKWARDS_COMPAT_AUTH_TOKEN=False,
        SECURITY_BACKWARDS_COMPAT_AUTH_TOKEN_INVALIDATE=True,
        SECURITY_TOKEN_AUTHENTICATION_HEADER="Authentication-Token",
        SECURITY_TOKEN_AUTHENTICATION_KEY="auth_token",
        SECURITY_RETURN_GENERIC_RESPONSES=True,
        SECURITY_CSRF_PROTECT_MECHANISMS=[],
        SECURITY_CSRF_IGNORE_UNAUTH_ENDPOINTS=True,
        SECURITY_FLASH_MESSAGES=False,
        SECURITY_LOGOUT_METHODS=["POST"],
        ## ----------------------------------------
        SESSION_COOKIE_NAME="__Host-task_session",
        SESSION_COOKIE_DOMAIN=None,
        SESSION_COOKIE_PATH="/",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SECURE=True,
        SESSION_COOKIE_SAMESITE="Strict",
        REMEMBER_COOKIE_NAME="__Host-task_remember",
        REMEMBER_COOKIE_DOMAIN=None,
        REMEMBER_COOKIE_PATH="/",
        REMEMBER_COOKIE_HTTPONLY=True,
        REMEMBER_COOKIE_SECURE=True,
        REMEMBER_COOKIE_SAMESITE="Strict",
        ## ----------------------------------------
        TRUSTED_HOSTS=[
            h.strip() for h in os.environ["TRUSTED_HOSTS"].split(",") if h.strip()
        ],
        PERMANENT_SESSION_LIFETIME=int(os.getenv("MAX_REQUEST_BYTES", "1800")),
        MAX_CONTENT_LENGTH=int(os.getenv("MAX_REQUEST_BYTES", "2000000")),
        WTF_CSRF_ENABLED=True,
        ## ----------------------------------------
        SQLALCHEMY_DATABASE_URI=db_auth_uri,
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SQLALCHEMY_ENGINE_OPTIONS={
            "pool_size": os.environ["DB_POOL_MIN_CONNECTIONS"],
            "max_overflow": os.environ["DB_POOL_MAX_CONNECTIONS"],
            "pool_timeout": os.environ["DB_POOL_TIMEOUT"],
            "pool_pre_ping": True,
        },
        ## ----------------------------------------
        RATELIMIT_STORAGE_URI=redis_uri,
        RATELIMIT_STRATEGY=os.getenv("RATE_LIMIT_STRATEGY", "moving-window"),
        RATELIMIT_HEADERS_ENABLED=True,
        RATELIMIT_DEFAULT=os.getenv("RATE_LIMIT_DEFAULT", "120 per minute"),
        RATELIMIT_ENABLED=os.getenv("RATE_LIMIT_ENABLED", "true").lower() == "true",
    )

    ## ----------------------------------------

    ## Create and initialize Flask Security
    security, db_auth, udstore_auth = create_security(app)

    ## ----------------------------------------

    ## Create an adapter for the DB_AUTH connection pool
    db_auth_adapter = DBAuthAdapter(db_auth, udstore_auth)
    logging.warning("db_auth_adapter created")

    ## EXIT SAFEGUARD: Close the DB_AUTH connection pool
    atexit.register(db_auth_adapter.close)

    ## ----------------------------------------

    ## Create an adapter for the DB_DATA connection pool
    db_data_adapter = DBDataAdapter(
        db_host=os.getenv("DB_HOST"),
        db_port=os.getenv("DB_PORT"),
        db_name=os.getenv("DB_DATA_NAME"),
        db_user=os.getenv("DB_DATA_USER"),
        db_password=read_secret_file("DB_DATA_PASSWORD_FILE"),
        db_pool_min=os.getenv("DB_POOL_MIN_CONNECTIONS"),
        db_pool_max=os.getenv("DB_POOL_MAX_CONNECTIONS"),
        db_pool_workers=os.getenv("DB_POOL_WORKERS"),
        db_pool_timeout=os.getenv("DB_POOL_TIMEOUT"),
    )
    logging.warning("db_data_adapter created")

    ## EXIT SAFEGUARD: Close the DB_DATA connection pool
    atexit.register(db_data_adapter.close)

    ## ----------------------------------------

    ## Create an encoder for categorical input data
    feature_encoder = FeatureEncoder(
        encoding_filepath=os.getenv("V_APP_FEATURE_ENCODING_FILE")
    )
    logging.warning("feature_encoder created")

    ## ----------------------------------------

    ## Create a wrapper for an ML model
    model_wrapper = ModelWrapper(
        model_filepath=os.getenv("V_APP_MODEL_FILE"),
        class_names=read_env_list("V_APP_MODEL_CLASS_NAMES_LIST"),
    )
    logging.warning("model_wrapper created")

    ## ----------------------------------------

    ## Rate limiting uses cache service
    ## Limits are shared by all WSGI workers
    limiter = Limiter(
        key_func=get_remote_address,
        storage_uri=redis_uri,
        strategy=os.getenv("RATE_LIMIT_STRATEGY", "moving-window"),
        default_limits=[os.getenv("RATE_LIMIT_DEFAULT", "120 per minute")],
        application_limits=[os.getenv("RATE_LIMIT_GLOBAL", "600 per minute")],
        meta_limits=[os.getenv("RATE_LIMIT_META", "10 per hour")],
        headers_enabled=os.getenv("RATE_LIMIT_HEADERS_ENABLED", "false").lower()
        == "true",
        key_prefix=os.getenv("RATE_LIMIT_KEY_PREFIX", "secure-task-api"),
        swallow_errors=False,
        in_memory_fallback_enabled=False,
        enabled=os.getenv("RATE_LIMIT_ENABLED", "true").lower() == "true",
    )

    limiter.init_app(app)

    ## ----------------------------------------

    ## The login route is handled by Flask Security
    ## Add a stricter login-specific limit in addition to global limits
    login_route = app.view_functions.get("security.login")
    if login_route is not None:
        app.view_functions["security.login"] = limiter.limit(
            os.environ["V_RATE_LIMIT_LOGIN_ROUTE"]
        )(login_route)

    ## ----------------------------------------

    ## Trust exactly one proxy hop from the WSGI workers
    ## Proxy service is the only service on the API's edge network
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)

    ## ----------------------------------------

    @app.after_request
    def add_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault(
            "Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'"
        )
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault(
            "Permissions-Policy", "camera=(), microphone=(), geolocation=()"
        )

        # Disable caching on non-static routes
        if request.endpoint != "static":
            response.headers.setdefault("Cache-Control", "no-store")

        # Enable HSTS when served over HTTPS
        if request.is_secure:
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
            )

        return response

    ## ----------------------------------------

    @app.errorhandler(HTTPException)
    def handle_http_error(e):
        errors = {
            400: "Bad request",
            401: "Authentication required",
            403: "Forbidden",
            404: "Not found",
            405: "Method not allowed",
            413: "Request too large",
            415: "Unsupported media type",
            429: "Rate limit exceeded",
        }
        return (
            jsonify(
                error=errors.get(e.code, "Request failed"),
                message=e.description,
            ),
            e.code,
        )

    ## ----------------------------------------

    @app.errorhandler(Exception)
    def handle_internal_error(e):
        logging.exception("unhandled exception: %s", str(e))

        return (
            jsonify(
                error="Internal Server Error",
                message="It's not you, it's me. I hope we can still be friends.",
            ),
            500,
        )

    ## ----------------------------------------

    @app.get("/")
    def route_home():
        return jsonify(status="ok")

    ## ----------------------------------------

    @app.get("/health")
    def route_health():
        return jsonify(status="ok")

    ## ----------------------------------------

    register_auth_admin_blueprint(
        app,
        limiter,
        db_auth_adapter=db_auth_adapter,
    )

    register_model_blueprint(
        app,
        limiter,
        feature_encoder=feature_encoder,
        model_wrapper=model_wrapper,
    )

    register_tasks_blueprint(
        app,
        limiter,
        db_data_adapter=db_data_adapter,
        feature_encoder=feature_encoder,
    )

    register_tasks_manager_blueprint(
        app,
        limiter,
        db_auth_adapter=db_auth_adapter,
        db_data_adapter=db_data_adapter,
    )

    return app


## ----------------------------------------
