"""security"""

from secrets import token_urlsafe

from flask import jsonify
from flask_security import Security, SQLAlchemyUserDatastore
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import Index, func

## ----------------------------------------

db_auth = SQLAlchemy()

## ----------------------------------------

user_roles = db_auth.Table(
    "user_roles",
    db_auth.metadata,
    db_auth.Column(
        "user_id",
        db_auth.Integer,
        db_auth.ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    db_auth.Column(
        "role_id",
        db_auth.Integer,
        db_auth.ForeignKey("roles.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)

## ----------------------------------------


class Role(db_auth.Model):
    __tablename__ = "roles"

    id = db_auth.Column(db_auth.Integer, primary_key=True)
    name = db_auth.Column(db_auth.String(80), nullable=False, unique=True)
    description = db_auth.Column(db_auth.String(255))

    def __repr__(self):
        return f"<Role {self.name}>"


## ----------------------------------------


class User(db_auth.Model):
    __tablename__ = "users"

    id = db_auth.Column(db_auth.Integer, primary_key=True)
    email = db_auth.Column(db_auth.String(255), nullable=False)
    password = db_auth.Column(db_auth.String(255), nullable=False)

    active = db_auth.Column(
        db_auth.Boolean,
        nullable=False,
        default=True,
    )

    fs_uniquifier = db_auth.Column(
        db_auth.String(64),
        nullable=False,
        unique=True,
        default=lambda: token_urlsafe(32),
    )

    confirmed_at = db_auth.Column(db_auth.DateTime(timezone=True))

    last_login_at = db_auth.Column(db_auth.DateTime(timezone=True))
    current_login_at = db_auth.Column(db_auth.DateTime(timezone=True))
    last_login_ip = db_auth.Column(db_auth.String(45))
    current_login_ip = db_auth.Column(db_auth.String(45))
    login_count = db_auth.Column(db_auth.Integer)

    roles = db_auth.relationship(
        "Role",
        secondary=user_roles,
        backref=db_auth.backref("users", lazy="dynamic"),
        lazy="selectin",
    )

    __table_args__ = (
        Index("ix_users_active", "active"),
        Index("ix_users_fs_uniquifier", "fs_uniquifier"),
        Index(
            "uq_users_email_lower",
            func.lower(email),
            unique=True,
        ),
    )

    def __repr__(self):
        return f"<User {self.email}>"


## ----------------------------------------


## Flask Security using SQLAlchemyUserDatastore
def create_security(app, security_with_cookies):

    if security_with_cookies:
        from flask_wtf.csrf import CSRFProtect

        csrf = CSRFProtect()
        csrf.init_app(app)

    db_auth.init_app(app)
    udstore_auth = SQLAlchemyUserDatastore(db_auth, User, Role)

    security = Security()
    security.init_app(app, udstore_auth)

    @security.unauthn_handler
    def unauthenticated(mechanisms, headers):
        return jsonify({"error": "Authentication required"}), 401, headers or {}

    @security.unauthz_handler
    def json_unauthz_handler(func, params):
        return jsonify({"error": "Forbidden"}), 403

    return security, db_auth, udstore_auth


## ----------------------------------------
