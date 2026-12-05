"""db_auth_adapter"""

from secrets import token_urlsafe

from flask_security.utils import hash_password
from sqlalchemy import func

from src.security import User, Role


class DBAuthAdapter:
    """Object to connect and communicate with the auth database"""

    def __init__(self, db, datastore):
        self.db = db
        self.datastore = datastore

    ## ----------------------------------------

    def close(self):
        self.db.session.remove()
        self.db.engine.dispose()

    ## ----------------------------------------

    @staticmethod
    def normalize_email(email):
        if not isinstance(email, str):
            raise ValueError("A valid email is required.")

        email = email.strip().lower()

        if not email or "@" not in email:
            raise ValueError("A valid email is required.")

        return email

    def get_user(self, user_id):
        return self.db.session.get(User, user_id)

    def get_user_by_email(self, email):
        email = self.normalize_email(email)

        return (
            self.db.session.query(User)
            .filter(func.lower(User.email) == email)
            .one_or_none()
        )

    def get_role(self, role_name):
        return self.datastore.find_role(role_name)

    # --------------------------------------------------
    # Role operations
    # --------------------------------------------------

    def create_role(self, name, description=None):
        if not isinstance(name, str) or not name.strip():
            raise ValueError("A role name is required.")

        name = name.strip().lower()

        try:
            existing = self.datastore.find_role(name)

            if existing:
                raise ValueError("Role already exists.")

            role = self.datastore.create_role(
                name=name,
                description=description,
            )

            self.db.session.commit()
            return role

        except Exception:
            self.db.session.rollback()
            raise

    def get_or_create_role(self, name, description=None):
        name = name.strip().lower()

        try:
            role = self.datastore.find_role(name)

            if role is None:
                role = self.datastore.create_role(
                    name=name,
                    description=description,
                )
                self.db.session.commit()

            return role

        except Exception:
            self.db.session.rollback()
            raise

    # --------------------------------------------------
    # User operations
    # --------------------------------------------------

    def add_user(
        self,
        email,
        password,
        roles=None,
        active=True,
        confirmed=True,
    ):
        email = self.normalize_email(email)

        if not isinstance(password, str) or len(password) < 12:
            raise ValueError("Password must contain at least 12 characters.")

        if self.get_user_by_email(email):
            raise ValueError("User already exists.")

        roles = roles or []

        try:
            role_objects = []

            for role_name in roles:
                role = self.get_role(role_name)

                if role is None:
                    raise ValueError(f"Unknown role: {role_name}")

                role_objects.append(role)

            user = self.datastore.create_user(
                email=email,
                password=hash_password(password),
                active=active,
                confirmed_at=(self.db.func.now() if confirmed else None),
                fs_uniquifier=token_urlsafe(32),
                roles=role_objects,
            )

            self.db.session.commit()
            return user

        except Exception:
            self.db.session.rollback()
            raise

    def update_user(self, user_id, email=None, active=None):
        user = self.get_user(user_id)

        if user is None:
            raise ValueError("User not found.")

        try:
            if email is not None:
                email = self.normalize_email(email)
                existing = self.get_user_by_email(email)

                if existing and existing.id != user.id:
                    raise ValueError("Email already in use.")

                user.email = email

            if active is not None:
                user.active = bool(active)

                if not user.active:
                    user.fs_uniquifier = token_urlsafe(32)

            self.db.session.commit()
            return user

        except Exception:
            self.db.session.rollback()
            raise

    def change_password(self, user_id, new_password):
        user = self.get_user(user_id)

        if user is None:
            raise ValueError("User not found.")

        if not isinstance(new_password, str) or len(new_password) < 12:
            raise ValueError("Password must contain at least 12 characters.")

        try:
            user.password = hash_password(new_password)
            user.fs_uniquifier = token_urlsafe(32)

            self.db.session.commit()
            return user

        except Exception:
            self.db.session.rollback()
            raise

    # --------------------------------------------------
    # User-role operations
    # --------------------------------------------------

    def assign_role(self, user_id, role_name):
        user = self.get_user(user_id)
        role = self.get_role(role_name)

        if user is None:
            raise ValueError("User not found.")

        if role is None:
            raise ValueError("Role not found.")

        try:
            if role not in user.roles:
                user.roles.append(role)

            self.db.session.commit()
            return user

        except Exception:
            self.db.session.rollback()
            raise

    def remove_role(self, user_id, role_name):
        user = self.get_user(user_id)
        role = self.get_role(role_name)

        if user is None:
            raise ValueError("User not found.")

        if role is None:
            raise ValueError("Role not found.")

        try:
            if role in user.roles:
                user.roles.remove(role)

            self.db.session.commit()
            return user

        except Exception:
            self.db.session.rollback()
            raise

    # --------------------------------------------------
    # Delete operations
    # --------------------------------------------------

    def remove_user(self, user_id):
        user = self.get_user(user_id)

        if user is None:
            raise ValueError("User not found.")

        try:
            self.db.session.delete(user)
            self.db.session.commit()

        except Exception:
            self.db.session.rollback()
            raise
