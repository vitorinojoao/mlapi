"""app"""

import os
import logging
import atexit

from flask import Flask, request, jsonify
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix

from src.security import create_security

from src.adapters.db_auth_adapter import DBAuthAdapter
from src.adapters.db_data_adapter import DBDataAdapter

from src.utils.feature_encoder import FeatureEncoder
from src.utils.model_wrapper import ModelWrapper
from src.utils.utils import read_secret_file, read_env_list

from src.blueprints.auth_admin_blueprint import register_auth_admin_blueprint
from src.blueprints.model_blueprint import register_model_blueprint
from src.blueprints.tasks_blueprint import register_tasks_blueprint
from src.blueprints.tasks_manager_blueprint import register_tasks_manager_blueprint

## ----------------------------------------


def create_app():
    ## Main function that is called by the entrypoint "run-app.py"
    logging.warning("entrypoint")

    app = Flask(__name__)

    security_with_cookies = True

    app.config.update(
        DEBUG=False,
        PROPAGATE_EXCEPTIONS=False,
        SECURITY_URL_PREFIX="/auth",
        ## ----------------------------------------
        # SECURITY_API_ENABLED=True,
        # SECURITY_API_ENABLED_METHODS=["token"],
        # SECURITY_CSRF_PROTECT_MECHANISMS=[],
        SECURITY_CSRF_PROTECT_MECHANISMS=["session", "basic"],
        SECURITY_CSRF_IGNORE_UNAUTH_ENDPOINTS=True,
        WTF_CSRF_CHECK_DEFAULT=False,
        WTF_CSRF_ENABLED=security_with_cookies,
        ## ----------------------------------------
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
        SECURITY_BACKWARDS_COMPAT_AUTH_TOKEN=False,
        SECURITY_BACKWARDS_COMPAT_AUTH_TOKEN_INVALIDATE=True,
        SECURITY_TOKEN_AUTHENTICATION_HEADER="Authentication-Token",
        SECURITY_TOKEN_AUTHENTICATION_KEY="auth_token",
        SECURITY_RETURN_GENERIC_RESPONSES=True,
        SECURITY_FLASH_MESSAGES=False,
        SECURITY_LOGOUT_METHODS=["POST"],
        ## ----------------------------------------
        SECURITY_PASSWORD_HASH=os.environ["SECURITY_PASSWORD_HASH"],
        SECURITY_PASSWORD_COMPLEXITY_CHECKER=os.environ[
            "SECURITY_PASSWORD_COMPLEXITY_CHECKER"
        ],
        SECURITY_PASSWORD_LENGTH_MIN=int(os.environ["SECURITY_PASSWORD_LENGTH_MIN"]),
        SECURITY_ZXCVBN_MINIMUM_SCORE=int(os.environ["SECURITY_ZXCVBN_MINIMUM_SCORE"]),
        SECURITY_PASSWORD_SALT=read_secret_file("SECURITY_PASSWORD_SALT_FILE"),
        SECRET_KEY=read_secret_file("SECURITY_SECRET_KEY_FILE"),
        ## ----------------------------------------
        SECURITY_TOKEN_MAX_AGE=int(os.environ["SECURITY_TOKEN_SECONDS"]),
        PERMANENT_SESSION_LIFETIME=int(os.environ["SECURITY_SESSION_COOKIE_SECONDS"]),
        REMEMBER_COOKIE_DURATION=int(os.environ["SECURITY_REMEMBER_COOKIE_SECONDS"]),
        MAX_CONTENT_LENGTH=int(os.environ["SECURITY_MAX_BODY_BYTES"]),
        TRUSTED_HOSTS=[
            h.strip()
            for h in os.environ["SECURITY_TRUSTED_HOSTS"].split(",")
            if h.strip()
        ],
        ## ----------------------------------------
        SESSION_COOKIE_NAME="__Host-task_session",
        SESSION_COOKIE_PATH="/",
        SESSION_COOKIE_SAMESITE="Strict",
        SESSION_COOKIE_DOMAIN=None,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SECURE=True,
        REMEMBER_COOKIE_NAME="__Host-task_remember",
        REMEMBER_COOKIE_PATH="/",
        REMEMBER_COOKIE_SAMESITE="Strict",
        REMEMBER_COOKIE_DOMAIN=None,
        REMEMBER_COOKIE_HTTPONLY=True,
        REMEMBER_COOKIE_SECURE=True,
        ## ----------------------------------------
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SQLALCHEMY_ENGINE_OPTIONS={
            "pool_size": os.environ["DB_POOL_MIN_CONNECTIONS"],
            "max_overflow": os.environ["DB_POOL_MAX_CONNECTIONS"],
            "pool_timeout": os.environ["DB_POOL_TIMEOUT"],
            "pool_pre_ping": True,
        },
        SQLALCHEMY_DATABASE_URI=f"{os.environ["DB_AUTH_URI_DRIVER"]}://{os.environ["DB_AUTH_USER"]}:{read_secret_file("DB_AUTH_PASSWORD_FILE")}@{os.environ["DB_HOST"]}:{os.environ["DB_PORT"]}/{os.environ["DB_AUTH_NAME"]}",
    )

    ## ----------------------------------------

    ## Setup Flask Security and create an adapter for the DB_AUTH connection pool
    security, db_auth, udstore_auth = create_security(app, security_with_cookies)
    db_auth_adapter = DBAuthAdapter(db_auth, udstore_auth)
    logging.warning("db_auth_adapter created")

    ## AT EXIT SAFEGUARD: Close the DB_AUTH connection pool
    atexit.register(db_auth_adapter.close)

    ## Trust exactly one proxy hop from the WSGI workers
    ## Proxy service is the only service on the API's edge network
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)

    ## ----------------------------------------

    ## Rate limiting uses cache service
    ## Limits are shared by all WSGI workers
    limiter = Limiter(
        key_func=get_remote_address,
        swallow_errors=False,
        in_memory_fallback_enabled=False,
        enabled=os.environ["RATE_LIMIT_ENABLED"].lower() == "true",
        headers_enabled=os.environ["RATE_LIMIT_HEADERS_ENABLED"].lower() == "true",
        key_prefix=os.environ["RATE_LIMIT_KEY_PREFIX"],
        strategy=os.environ["RATE_LIMIT_STRATEGY"],
        default_limits=[os.environ["RATE_LIMIT_DEFAULT"]],
        meta_limits=[os.environ["RATE_LIMIT_META"]],
        storage_uri=f"{os.environ["CACHE_URI_DRIVER"]}://:{read_secret_file("CACHE_PASSWORD_FILE")}@{os.environ["CACHE_HOST"]}:{os.environ["CACHE_PORT"]}/0",
    )
    limiter.init_app(app)

    ## The login route is handled by Flask Security
    ## Add a stricter login-specific limit in addition to global limits
    login_route = app.view_functions.get("security.login")
    if login_route is not None:
        app.view_functions["security.login"] = limiter.limit(
            os.environ["V_RATE_LIMIT_LOGIN_ROUTE"]
        )(login_route)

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

    ## AT EXIT SAFEGUARD: Close the DB_DATA connection pool
    atexit.register(db_data_adapter.close)

    ## Create an encoder for categorical input data
    feature_encoder = FeatureEncoder(
        encoding_filepath=os.getenv("V_APP_FEATURE_ENCODING_FILE")
    )
    logging.warning("feature_encoder created")

    ## Create a wrapper for an ML model
    model_wrapper = ModelWrapper(
        model_filepath=os.getenv("V_APP_MODEL_FILE"),
        class_names=read_env_list("V_APP_MODEL_CLASS_NAMES_LIST"),
    )
    logging.warning("model_wrapper created")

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

    @app.get("/health")
    def route_health():
        return jsonify(status="ok")

    ## ----------------------------------------

    register_auth_admin_blueprint(app, limiter, db_auth_adapter=db_auth_adapter)

    register_model_blueprint(
        app, limiter, feature_encoder=feature_encoder, model_wrapper=model_wrapper
    )

    register_tasks_blueprint(
        app, limiter, db_data_adapter=db_data_adapter, feature_encoder=feature_encoder
    )

    register_tasks_manager_blueprint(
        app, limiter, db_auth_adapter=db_auth_adapter, db_data_adapter=db_data_adapter
    )

    return app


## ----------------------------------------
