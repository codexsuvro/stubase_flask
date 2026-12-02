from flask.views import MethodView
from flask_smorest import Blueprint, abort
from flask_jwt_extended import get_jwt_identity
from app.auth.permissions import role_required
from app.analytics.repository import KpiPeriodError
from app.analytics.schemas import AcademicKpiQuerySchema
from app.dashboard.schemas import (
    AdminDashboardSchema,
    DashboardMetricsSchema,
    StudentDashboardSchema,
)
from app.dashboard.service import DashboardService


blp = Blueprint(
    "Dashboard",
    __name__,
    url_prefix="/dashboard",
    description="Role-based dashboard analytics.",
)


@blp.route("/admin")
class AdminDashboardResource(MethodView):

    @blp.doc(
        summary="Get administrator dashboard",
        description=(
            "Returns unfiltered institution-wide legacy metrics. Supplying "
            "an academic_year_id, semester_id, or department_id also returns "
            "period_academic_kpis using the deterministic KPI definitions."
        ),
        security=[{"bearerAuth": []}],
    )
    @blp.arguments(AcademicKpiQuerySchema, location="query")
    @blp.response(200, AdminDashboardSchema)
    @role_required("ADMIN")
    def get(self, query):
        try:
            return DashboardService.get_admin_dashboard(
                academic_year_id=query.get("academic_year_id"),
                semester_id=query.get("semester_id"),
                department_id=query.get("department_id"),
            )
        except KpiPeriodError as exc:
            abort(422, message=str(exc))


@blp.route("/faculty")
class FacultyDashboardResource(MethodView):

    @blp.doc(
        summary="Get faculty dashboard",
        description=(
            "Returns dashboard metrics for courses assigned "
            "to the authenticated faculty member."
        ),
        security=[{"bearerAuth": []}],
    )
    @blp.response(200, DashboardMetricsSchema)
    @role_required("FACULTY")
    def get(self):

        return DashboardService.get_faculty_dashboard(
            user_id=get_jwt_identity()
        )


@blp.route("/student")
class StudentDashboardResource(MethodView):

    @blp.doc(
        summary="Get student dashboard",
        description=(
            "Returns academic metrics and upcoming assessments "
            "for the authenticated student."
        ),
        security=[{"bearerAuth": []}],
    )
    @blp.response(200, StudentDashboardSchema)
    @role_required("STUDENT")
    def get(self):

        return DashboardService.get_student_dashboard(
            user_id=get_jwt_identity()
        )
