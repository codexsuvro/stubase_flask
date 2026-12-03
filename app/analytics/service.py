from app.analytics.repository import get_academic_kpis
from app.analytics.exporters import (
    build_academic_kpi_pdf,
    build_academic_kpi_xlsx,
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
