from flask import send_file
from flask.views import MethodView
from flask_smorest import Blueprint, abort

from app.analytics.repository import KpiPeriodError
from app.analytics.schemas import (
    AcademicKpiQuerySchema,
    AcademicKpiResponseSchema,
    AnalyticsReadinessResponseSchema,
    AtRiskInsightsQuerySchema,
    AtRiskInsightsResponseSchema,
)
from app.analytics.service import (
    export_academic_kpi_report,
    export_at_risk_report,
    get_analytics_readiness_overview,
    get_academic_kpi_overview,
    get_at_risk_student_overview,
)
from app.auth.permissions import role_required
from app.production.caching import cache_get, cache_set, make_key
from app.production.rate_limit import export_limit


blp = Blueprint(
    "Analytics",
    __name__,
    url_prefix="/analytics",
    description="Period-scoped academic analytics and institutional KPIs.",
)


def _academic_kpi_export(query, output_format):
    try:
        report, export_file = export_academic_kpi_report(
            output_format=output_format,
            academic_year_id=query.get("academic_year_id"),
            semester_id=query.get("semester_id"),
            department_id=query.get("department_id"),
        )
    except KpiPeriodError as exc:
        abort(422, message=str(exc))

    extension, mimetype = {
        "pdf": ("pdf", "application/pdf"),
        "xlsx": (
            "xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        ),
    }[output_format]
    filename = (
        "academic-kpi-report-"
        f"{report['generated_at'].strftime('%Y%m%dT%H%M%SZ')}.{extension}"
    )
    response = send_file(
        export_file,
        mimetype=mimetype,
        as_attachment=True,
        download_name=filename,
        max_age=0,
    )
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


def _at_risk_export(query, output_format):
    try:
        report, export_file = export_at_risk_report(
            output_format=output_format,
            academic_year_id=query.get("academic_year_id"),
            semester_id=query.get("semester_id"),
            department_id=query.get("department_id"),
        )
    except KpiPeriodError as exc:
        abort(422, message=str(exc))

    extension, mimetype = {
        "pdf": ("pdf", "application/pdf"),
        "xlsx": (
            "xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        ),
    }[output_format]
    filename = (
        "at-risk-student-report-"
        f"{report['generated_at'].strftime('%Y%m%dT%H%M%SZ')}.{extension}"
    )
    response = send_file(
        export_file,
        mimetype=mimetype,
        as_attachment=True,
        download_name=filename,
        max_age=0,
    )
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@blp.route("/readiness")
class AnalyticsReadinessResource(MethodView):
    @blp.doc(
        summary="Get analytics data-readiness summary",
        description=(
            "Returns institution-wide aggregate source coverage and "
            "read-only academic-calendar date/status findings. It does not "
            "change calendar records or determine dropout-model readiness."
        ),
        security=[{"bearerAuth": []}],
    )
    @blp.response(200, AnalyticsReadinessResponseSchema)
    @role_required("ADMIN")
    def get(self):
        key = make_key("analytics.readiness")
        cached = cache_get(key)
        if cached is not None:
            return cached
        result = get_analytics_readiness_overview()
        cache_set(key, result)
        return result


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
        key = make_key(
            "analytics.kpis",
            query.get("academic_year_id"),
            query.get("semester_id"),
            query.get("department_id"),
        )
        cached = cache_get(key)
        if cached is not None:
            return cached
        try:
            result = get_academic_kpi_overview(
                academic_year_id=query.get("academic_year_id"),
                semester_id=query.get("semester_id"),
                department_id=query.get("department_id"),
            )
        except KpiPeriodError as exc:
            abort(422, message=str(exc))
        cache_set(key, result)
        return result


@blp.route("/insights/at-risk")
class AtRiskStudentInsightsResource(MethodView):
    @blp.doc(
        summary="Get explainable student at-risk indicators",
        description=(
            "Returns paginated, evidence-backed staff-review indicators "
            "for currently enrolled students. It does not calculate a "
            "combined score or predict dropout."
        ),
        security=[{"bearerAuth": []}],
    )
    @blp.arguments(AtRiskInsightsQuerySchema, location="query")
    @blp.response(200, AtRiskInsightsResponseSchema)
    @role_required("ADMIN")
    def get(self, query):
        key = make_key(
            "analytics.at_risk",
            query.get("academic_year_id"),
            query.get("semester_id"),
            query.get("department_id"),
            query["page"],
            query["per_page"],
        )
        cached = cache_get(key)
        if cached is not None:
            return cached
        try:
            result = get_at_risk_student_overview(
                academic_year_id=query.get("academic_year_id"),
                semester_id=query.get("semester_id"),
                department_id=query.get("department_id"),
                page=query["page"],
                per_page=query["per_page"],
            )
        except KpiPeriodError as exc:
            abort(422, message=str(exc))
        cache_set(key, result)
        return result


@blp.route("/reports/academic.pdf")
class AcademicKpiPdfExportResource(MethodView):
    @blp.doc(
        summary="Download academic KPI report as PDF",
        description=(
            "Downloads an administrator-only PDF with the selected KPI "
            "scope, deterministic metrics, intake trend, grade distribution, "
            "generation time, and methodology."
        ),
        responses={
            200: {
                "description": "Generated PDF attachment.",
                "content": {
                    "application/pdf": {
                        "schema": {"type": "string", "format": "binary"}
                    }
                },
            }
        },
        security=[{"bearerAuth": []}],
    )
    @blp.arguments(AcademicKpiQuerySchema, location="query")
    @role_required("ADMIN")
    @export_limit
    def get(self, query):
        return _academic_kpi_export(query, "pdf")


@blp.route("/reports/academic.xlsx")
class AcademicKpiXlsxExportResource(MethodView):
    @blp.doc(
        summary="Download academic KPI report as Excel",
        description=(
            "Downloads an administrator-only XLSX workbook with summary, "
            "monthly enrollment, grade distribution, semester enrollment, "
            "scope, and methodology sheets."
        ),
        responses={
            200: {
                "description": "Generated XLSX workbook attachment.",
                "content": {
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": {
                        "schema": {"type": "string", "format": "binary"}
                    }
                },
            }
        },
        security=[{"bearerAuth": []}],
    )
    @blp.arguments(AcademicKpiQuerySchema, location="query")
    @role_required("ADMIN")
    @export_limit
    def get(self, query):
        return _academic_kpi_export(query, "xlsx")


@blp.route("/reports/at-risk.pdf")
class AtRiskPdfExportResource(MethodView):
    @blp.doc(
        summary="Download explainable at-risk student report as PDF",
        description=(
            "Downloads an administrator-only PDF with current at-risk "
            "student evidence and source-data coverage."
        ),
        responses={
            200: {
                "description": "Generated PDF attachment.",
                "content": {
                    "schema": {"type": "string", "format": "binary"}
                },
            }
        },
        security=[{"bearerAuth": []}],
    )
    @blp.arguments(AcademicKpiQuerySchema, location="query")
    @role_required("ADMIN")
    @export_limit
    def get(self, query):
        return _at_risk_export(query, "pdf")


@blp.route("/reports/at-risk.xlsx")
class AtRiskXlsxExportResource(MethodView):
    @blp.doc(
        summary="Download explainable at-risk student report as Excel",
        description=(
            "Downloads an administrator-only XLSX workbook with at-risk "
            "student evidence and source-data coverage."
        ),
        responses={
            200: {
                "description": "Generated XLSX attachment.",
                "content": {
                    "schema": {"type": "string", "format": "binary"}
                },
            }
        },
        security=[{"bearerAuth": []}],
    )
    @blp.arguments(AcademicKpiQuerySchema, location="query")
    @role_required("ADMIN")
    @export_limit
    def get(self, query):
        return _at_risk_export(query, "xlsx")
