"""tasks_manager_blueprint"""

from flask import Blueprint, current_app, request, jsonify
from flask_security import auth_required, roles_accepted, current_user


def register_tasks_manager_blueprint(
    app,
    limiter,
    db_auth_adapter,
    db_data_adapter,
):
    bp = Blueprint("tasks_manager", __name__, url_prefix="/tasks/manager")

    app.extensions["bp_manage_db_auth"] = db_auth_adapter
    app.extensions["bp_manage_db_data"] = db_data_adapter

    ## ----------------------------------------

    @bp.get("/")
    ## General limits can be overriden with a custom limit in each route
    ## @limiter.limit("120 per minute")
    @auth_required("token")
    @roles_accepted("privileged", "admin")
    def head_manage():
        return jsonify(status="ok")

    ## ----------------------------------------

    # @admin_bp.get("/tasks")
    # @limiter.limit(os.getenv("RATE_LIMIT_ADMIN_READS", "30 per minute"))
    # @require_roles("privileged", "admin")
    # def all_task_timestamps():
    #     with cfg_conn() as c, c.cursor() as cur:
    #         cur.execute(
    #             "SELECT task_id,user_id,created_at,status FROM pending_tasks ORDER BY created_at"
    #         )
    #         pending = [
    #             {
    #                 **r,
    #                 "task_id": str(r["task_id"]),
    #                 "created_at": r["created_at"].isoformat(),
    #             }
    #             for r in cur.fetchall()
    #         ]
    #         cur.execute(
    #             "SELECT task_id,user_id,created_at,completed_at,status FROM completed_tasks ORDER BY completed_at DESC"
    #         )
    #         completed = [
    #             {
    #                 **r,
    #                 "task_id": str(r["task_id"]),
    #                 "created_at": r["created_at"].isoformat(),
    #                 "completed_at": r["completed_at"].isoformat(),
    #             }
    #             for r in cur.fetchall()
    #         ]
    #     return jsonify(pending=pending, completed=completed)

    # @admin_bp.get("/users/<user_id>/tasks")
    # @limiter.limit(os.getenv("RATE_LIMIT_ADMIN_READS", "30 per minute"))
    # @require_roles("privileged", "admin")
    # def user_task_timestamps(user_id):
    #     with cfg_conn() as c, c.cursor() as cur:
    #         cur.execute(
    #             "SELECT task_id,created_at,status FROM pending_tasks WHERE user_id=%s ORDER BY created_at",
    #             (user_id,),
    #         )
    #         pending = cur.fetchall()
    #         cur.execute(
    #             "SELECT task_id,created_at,completed_at,status FROM completed_tasks WHERE user_id=%s ORDER BY completed_at DESC",
    #             (user_id,),
    #         )
    #         completed = cur.fetchall()
    #     fmt = lambda rows: [
    #         {
    #             k: (
    #                 v.isoformat()
    #                 if isinstance(v, datetime)
    #                 else str(v) if k == "task_id" else v
    #             )
    #             for k, v in r.items()
    #         }
    #         for r in rows
    #     ]
    #     return jsonify(pending=fmt(pending), completed=fmt(completed))

    # @admin_bp.post("/config")
    # @limiter.limit(os.getenv("RATE_LIMIT_ADMIN_MUTATIONS", "10 per minute"))
    # @require_roles("admin")
    # def update_config():
    #     try:
    #         b = parse_json()
    #         workers = int(b["worker_count"])
    #         order = b["task_order"]
    #         sleep = int(b["worker_sleep_seconds"])
    #         pending = int(b["pending_ttl_seconds"])
    #         completed = int(b["completed_ttl_seconds"])
    #     except Exception:
    #         return fail("Required configuration fields are missing or invalid", 400)
    #     if (
    #         not 1 <= workers <= 32
    #         or order not in ("oldest", "newest")
    #         or not 1 <= sleep <= 3600
    #         or pending < 0
    #         or completed < 0
    #     ):
    #         return fail("Configuration values out of range", 400)
    #     with cfg_conn() as c, c.cursor() as cur:
    #         cur.execute(
    #             "INSERT INTO system_config(worker_count,task_order,worker_sleep_seconds,pending_ttl_seconds,completed_ttl_seconds) VALUES (%s,%s,%s,%s,%s) RETURNING config_id,created_at",
    #             (workers, order, sleep, pending, completed),
    #         )
    #         r = cur.fetchone()
    #     return (
    #         jsonify(config_id=r["config_id"], created_at=r["created_at"].isoformat()),
    #         201,
    #     )

    ## ----------------------------------------

    app.register_blueprint(bp)
