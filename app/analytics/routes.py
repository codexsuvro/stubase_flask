from flask.views import MethodView
from flask_smorest import Blueprint, abort

from app.analytics.repository import KpiPeriodError
from app.analytics.schemas import (
    AcademicKpiQuerySchema,
    AcademicKpiResponseSchema,
)
from app.analytics.service import get_academic_kpi_overview
from app.auth.permissions import role_required


blp = Blueprint(
    "Analytics",
    __name__,
    url_prefix="/analytics",
    description="Period-scoped academic analytics and institutional KPIs.",
)


@blp.route("/kpis/academic")
class AcademicKpiOverviewResource(MethodView):
    @blp.doc(
        summary="Get academic KPI overview",
        description=(
            "Returns period-scoped enrollment, class-meeting attendance, "
            "published-grade, and assignment KPIs, including monthly "
            "enrollment intake and published letter-grade distribution. "
            "Defaults to the unambiguous active semester."
        ),
        security=[{"bearerAuth": []}],
    )
    @blp.arguments(AcademicKpiQuerySchema, location="query")
    @blp.response(200, AcademicKpiResponseSchema)
    @role_required("ADMIN")
    def get(self, query):
        try:
            return get_academic_kpi_overview(
                academic_year_id=query.get("academic_year_id"),
                semester_id=query.get("semester_id"),
                department_id=query.get("department_id"),
            )
        except KpiPeriodError as exc:
            abort(422, message=str(exc))
