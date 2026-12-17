from app.analytics.repository import get_academic_kpis
from app.analytics.readiness_repository import get_analytics_data_readiness
from app.analytics.risk_repository import get_at_risk_student_insights
from app.analytics.exporters import (
    build_academic_kpi_pdf,
    build_academic_kpi_xlsx,
    build_at_risk_pdf,
    build_at_risk_xlsx,
)


def get_academic_kpi_overview(
    *,
    academic_year_id=None,
    semester_id=None,
    department_id=None,
):
    return get_academic_kpis(
        academic_year_id=academic_year_id,
        semester_id=semester_id,
        department_id=department_id,
    )


def get_at_risk_student_overview(
    *,
    academic_year_id=None,
    semester_id=None,
    department_id=None,
    page=1,
    per_page=50,
):
    return get_at_risk_student_insights(
        academic_year_id=academic_year_id,
        semester_id=semester_id,
        department_id=department_id,
        page=page,
        per_page=per_page,
    )


def get_analytics_readiness_overview():
    return get_analytics_data_readiness()


def export_academic_kpi_report(
    *,
    output_format,
    academic_year_id=None,
    semester_id=None,
    department_id=None,
):
    report = get_academic_kpi_overview(
        academic_year_id=academic_year_id,
        semester_id=semester_id,
        department_id=department_id,
    )
    exporters = {
        "pdf": build_academic_kpi_pdf,
        "xlsx": build_academic_kpi_xlsx,
    }
    try:
        exporter = exporters[output_format]
    except KeyError as exc:
        raise ValueError("Unsupported academic KPI export format.") from exc
    return report, exporter(report)


def export_at_risk_report(
    *,
    output_format,
    academic_year_id=None,
    semester_id=None,
    department_id=None,
):
    report = get_at_risk_student_insights(
        academic_year_id=academic_year_id,
        semester_id=semester_id,
        department_id=department_id,
        page=1,
        per_page=10000,
        export_all=True,
    )
    exporters = {
        "pdf": build_at_risk_pdf,
        "xlsx": build_at_risk_xlsx,
    }
    try:
        exporter = exporters[output_format]
    except KeyError as exc:
        raise ValueError("Unsupported at-risk report format.") from exc
    return report, exporter(report)
