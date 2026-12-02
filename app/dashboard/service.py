from werkzeug.exceptions import NotFound, Forbidden
from app.extensions import db
from app.models.faculty import Faculty
from app.models.student import Student
from app.dashboard.repository import DashboardRepository
from app.analytics.service import get_academic_kpi_overview


class DashboardService:

    @staticmethod
    def get_admin_dashboard(
        *,
        academic_year_id=None,
        semester_id=None,
        department_id=None,
    ):
        dashboard = DashboardRepository.get_admin_overview()
        dashboard["legacy_metrics_scope"] = {
            "population": "INSTITUTION_WIDE",
            "attendance_and_assessments": "ALL_AVAILABLE_RECORDS",
            "active_enrollments": "CURRENT_STATUS",
        }

        if any(
            value is not None
            for value in (academic_year_id, semester_id, department_id)
        ):
            dashboard["period_academic_kpis"] = get_academic_kpi_overview(
                academic_year_id=academic_year_id,
                semester_id=semester_id,
                department_id=department_id,
            )

        return dashboard

    @staticmethod
    def get_faculty_dashboard(user_id):
        faculty = db.session.query(Faculty).filter_by(
            user_id=user_id
        ).first()

        if not faculty:
            raise NotFound("Faculty profile not found.")

        dashboard = DashboardRepository.get_faculty_overview(
            faculty.id
        )

        return dashboard

    @staticmethod
    def get_student_dashboard(user_id):
        student = db.session.query(Student).filter_by(
            user_id=user_id
        ).first()

        if not student:
            raise NotFound("Student profile not found.")

        dashboard = DashboardRepository.get_student_overview(
            student.id
        )

        return dashboard
