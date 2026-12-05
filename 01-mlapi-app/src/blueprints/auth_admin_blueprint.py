"""auth_admin_blueprint"""

from flask import Blueprint, current_app, request, jsonify
from flask_security import auth_required, roles_accepted


def register_auth_admin_blueprint(
    app,
    limiter,
    db_auth_adapter,
):
    bp = Blueprint("auth_admin", __name__, url_prefix="/auth/admin")

    app.extensions["bp_auth_db_auth"] = db_auth_adapter

    ## ----------------------------------------

    @bp.get("/")
    @limiter.limit("20 per minute")
    @auth_required("token")
    def head_auth():
        return jsonify(status="ok")

    ## ----------------------------------------

    # @app.post("/api/admin/users")
    # @auth_required("token")
    # @roles_accepted("admin")
    # def create_user():
    #     data = request.get_json(silent=True) or {}

    #     try:
    #         user = app.extensions["bp_auth_db_auth"].add_user(
    #             email=data.get("email"),
    #             password=data.get("password"),
    #             roles=data.get("roles", []),
    #             active=data.get("active", True),
    #         )

    #         return (
    #             jsonify(
    #                 {
    #                     "message": "User created.",
    #                     "user": {
    #                         "id": user.id,
    #                         "email": user.email,
    #                         "roles": [role.name for role in user.roles],
    #                     },
    #                 }
    #             ),
    #             201,
    #         )

    #     except ValueError as exc:
    #         return jsonify({"error": str(exc)}), 400

    #     except Exception:
    #         app.logger.exception("User creation failed")

    #         return jsonify({"error": "Unable to create user."}), 500

    # @app.patch("/api/admin/users/<int:user_id>")
    # @auth_required("token")
    # @roles_accepted("admin")
    # def update_user(user_id):
    #     data = request.get_json(silent=True) or {}

    #     try:
    #         user = app.extensions["bp_auth_db_auth"].update_user(
    #             user_id=user_id,
    #             email=data.get("email"),
    #             active=data.get("active"),
    #         )

    #         return (
    #             jsonify(
    #                 {
    #                     "message": "User updated.",
    #                     "user": {
    #                         "id": user.id,
    #                         "email": user.email,
    #                         "active": user.active,
    #                     },
    #                 }
    #             ),
    #             200,
    #         )

    #     except ValueError as exc:
    #         return jsonify({"error": str(exc)}), 400

    #     except Exception:
    #         app.logger.exception("User update failed")

    #         return jsonify({"error": "Unable to update user."}), 500

    # @app.delete("/api/admin/users/<int:user_id>")
    # @auth_required("token")
    # @roles_accepted("admin")
    # def delete_user(user_id):
    #     try:
    #         app.extensions["bp_auth_db_auth"].remove_user(user_id)

    #         return jsonify({"message": "User deleted."}), 200

    #     except ValueError as exc:
    #         return jsonify({"error": str(exc)}), 404

    #     except Exception:
    #         app.logger.exception("User deletion failed")

    #         return jsonify({"error": "Unable to delete user."}), 500

    # @app.post("/api/admin/users/<int:user_id>/password")
    # @auth_required("token")
    # @roles_accepted("admin")
    # def reset_user_password(user_id):
    #     data = request.get_json(silent=True) or {}

    #     try:
    #         app.extensions["bp_auth_db_auth"].change_password(
    #             user_id,
    #             data.get("new_password"),
    #         )

    #         return jsonify({"message": "Password reset successfully."}), 200

    #     except ValueError as exc:
    #         return jsonify({"error": str(exc)}), 400

    #     except Exception:
    #         app.logger.exception("Password reset failed")

    #         return jsonify({"error": "Unable to reset password."}), 500

    # @app.post("/api/admin/users/<int:user_id>/roles")
    # @auth_required("token")
    # @roles_accepted("admin")
    # def assign_user_role(user_id):
    #     data = request.get_json(silent=True) or {}

    #     try:
    #         user = app.extensions["bp_auth_db_auth"].assign_role(
    #             user_id,
    #             data.get("role"),
    #         )

    #         return (
    #             jsonify(
    #                 {
    #                     "message": "Role assigned.",
    #                     "roles": [role.name for role in user.roles],
    #                 }
    #             ),
    #             200,
    #         )

    #     except ValueError as exc:
    #         return jsonify({"error": str(exc)}), 400

    #     except Exception:
    #         app.logger.exception("Role assignment failed")

    #         return jsonify({"error": "Unable to assign role."}), 500

    # @app.delete("/api/admin/users/<int:user_id>/roles/<string:role_name>")
    # @auth_required("token")
    # @roles_accepted("admin")
    # def remove_user_role(user_id, role_name):
    #     try:
    #         user = app.extensions["bp_auth_db_auth"].remove_role(
    #             user_id,
    #             role_name,
    #         )

    #         return (
    #             jsonify(
    #                 {
    #                     "message": "Role removed.",
    #                     "roles": [role.name for role in user.roles],
    #                 }
    #             ),
    #             200,
    #         )

    #     except ValueError as exc:
    #         return jsonify({"error": str(exc)}), 400

    #     except Exception:
    #         app.logger.exception("Role removal failed")

    #         return jsonify({"error": "Unable to remove role."}), 500

    ## ----------------------------------------

    app.register_blueprint(bp)
