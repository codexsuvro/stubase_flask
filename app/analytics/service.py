from app.analytics.repository import get_academic_kpis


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
