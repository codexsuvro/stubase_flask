from flask import Flask, jsonify
from app.config import Config
from app.extensions import (
    db,
    migrate,
    cors,
    api,
    jwt,
)
from app.seeds.seed import seed
import click
from datetime import UTC, datetime
from sqlalchemy import select, delete, text
from sqlalchemy.exc import SQLAlchemyError

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    
    db.init_app(app)
    
    from app import models
    
    migrate.init_app(app, db)
    cors.init_app(app)
    api.init_app(app)
    jwt.init_app(app)
    
    from app.models.token_blocklist import TokenBlocklist
    from app.auth.repository import get_user_by_id
    from app.models.attendance_audit import AttendanceAudit
    
    @jwt.token_in_blocklist_loader
    def check_if_token_revoked(jwt_header, jwt_payload):
        
        # Explicitly reject tokens without the expected claims.
        jti = jwt_payload.get("jti")
        user_id = jwt_payload.get("sub")
        token_version = jwt_payload.get("token_version")

        if not jti or not user_id or token_version is None:
            return True

        # Reject tokens explicitly revoked during logout.
        statement = select(TokenBlocklist.id).where(
            TokenBlocklist.jti == jti
        )
        if db.session.scalar(statement) is not None:
            return True

        # Reject tokens belonging to missing or inactive accounts.
        user = get_user_by_id(user_id)
        if user is None or not user.is_active or not user.is_verified:
            return True

        # Reject all tokens issued before a password change.
        return token_version != user.token_version

    from app.auth.routes import blp as auth_blueprint
    from app.users.routes import blp as users_blueprint
    from app.student_lifecycle.routes import blp as student_lifecycle_blueprint
    from app.departments.routes import blp as departments_blueprint
    from app.courses.routes import blp as courses_blueprint
    from app.enrollments.routes import blp as enrollments_blueprint
    from app.attendance.routes import blp as attendance_blueprint
    from app.assessments.routes import blp as assessments_blueprint
    from app.results.routes import blp as results_blueprint
    from app.dashboard.routes import blp as dashboard_blueprint
    from app.academic_calendar.routes import blp as academic_calendar_blueprint
    from app.course_offerings.routes import blp as course_offerings_blueprint
    from app.timetable.routes import blp as timetable_blueprint
    from app.course_prerequisites.routes import blp as course_prerequisites_blueprint
    from app.waitlists.routes import blp as waitlists_blueprint
    from app.grading.routes import blp as grading_blueprint
    from app.faculty_workload.routes import blp as faculty_workload_blueprint
    from app.assignments.routes import blp as assignments_blueprint
    from app.curricula.routes import blp as curricula_blueprint
    from app.notifications.routes import blp as notifications_blueprint
    from app.announcements.routes import blp as announcements_blueprint
    from app.finance.routes import blp as finance_blueprint
    from app.scholarships.routes import blp as scholarships_blueprint
    from app.dues.routes import blp as dues_blueprint
    from app.analytics.routes import blp as analytics_blueprint
    
    api.register_blueprint(auth_blueprint)
    api.register_blueprint(users_blueprint)
    api.register_blueprint(student_lifecycle_blueprint)
    api.register_blueprint(departments_blueprint)
    api.register_blueprint(courses_blueprint)
    api.register_blueprint(enrollments_blueprint)
    api.register_blueprint(attendance_blueprint)
    api.register_blueprint(assessments_blueprint)
    api.register_blueprint(results_blueprint)
    api.register_blueprint(dashboard_blueprint)
    api.register_blueprint(academic_calendar_blueprint)
    api.register_blueprint(course_offerings_blueprint)
    api.register_blueprint(timetable_blueprint)
    api.register_blueprint(course_prerequisites_blueprint)
    api.register_blueprint(waitlists_blueprint)
    api.register_blueprint(grading_blueprint)
    api.register_blueprint(faculty_workload_blueprint)
    api.register_blueprint(assignments_blueprint)
    api.register_blueprint(curricula_blueprint)
    api.register_blueprint(notifications_blueprint)
    api.register_blueprint(announcements_blueprint)
    api.register_blueprint(finance_blueprint)
    api.register_blueprint(scholarships_blueprint)
    api.register_blueprint(dues_blueprint)
    api.register_blueprint(analytics_blueprint)

    @app.get("/health")
    def health_check():
        response = jsonify({"status": "ok"})
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/ready")
    def readiness_check():
        try:
            db.session.execute(text("SELECT 1"))
        except SQLAlchemyError as exc:
            db.session.rollback()
            app.logger.error(
                "Database readiness check failed (%s).",
                type(exc).__name__,
            )
            response = jsonify(
                {
                    "status": "not_ready",
                    "checks": {"database": "unavailable"},
                }
            )
            response.headers["Cache-Control"] = "no-store"
            return response, 503

        response = jsonify(
            {
                "status": "ready",
                "checks": {"database": "ok"},
            }
        )
        response.headers["Cache-Control"] = "no-store"
        return response
    
    app.cli.add_command(seed)

    @app.cli.command("dispatch-notification-emails")
    @click.option(
        "--limit",
        type=click.IntRange(min=1, max=500),
        default=50,
        show_default=True,
        help="Maximum number of queued messages to process.",
    )
    def dispatch_notification_emails(limit):
        """Send queued notification emails and update delivery status."""
        from app.notifications.delivery import (
            NotificationEmailConfigurationError,
            dispatch_pending_email_deliveries,
        )

        try:
            counts = dispatch_pending_email_deliveries(limit=limit)
        except NotificationEmailConfigurationError as exc:
            raise click.ClickException(str(exc)) from exc

        click.echo(
            "Notification email dispatch complete: "
            f"{counts['sent']} sent, "
            f"{counts['retrying']} retrying, "
            f"{counts['failed']} failed."
        )
        if counts["retrying"] or counts["failed"]:
            raise click.ClickException(
                "Some notification emails were not delivered; "
                "inspect the notification delivery records before retrying."
            )
    
    @app.cli.command("cleanup-revoked-tokens")
    def cleanup_revoked_tokens():
        """Delete blocklist entries for tokens that have expired."""
        statement = delete(TokenBlocklist).where(
            TokenBlocklist.expires_at < datetime.now(UTC)
        )

        try:
            result = db.session.execute(statement)
            deleted_count = result.rowcount or 0
            db.session.commit()
        except Exception:
            db.session.rollback()
            raise

        click.echo(
            f"Removed {deleted_count} expired token record(s)."
        )

    return app