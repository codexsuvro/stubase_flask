from datetime import UTC, datetime

from sqlalchemy import and_, case, func, or_, select, union

from app.analytics.repository import (
    _enrollment_status_at,
    _offering_scope,
    _resolve_scope,
)
from app.attendance.constants import DEFAULT_MINIMUM_ATTENDANCE_PERCENTAGE
from app.assignments.models import Assignment, AssignmentSubmission
from app.extensions import db
from app.models.assessment import Assessment
from app.models.assessment_participation import (
    AssessmentParticipation,
    AssessmentParticipationRoster,
)
from app.models.attendance import Attendance
from app.models.course import Course
from app.models.course_grade import CourseGrade
from app.models.course_offering import CourseOffering
from app.models.enrollment import Enrollment
from app.models.student import Student
from app.timetable.models import ClassSession, ClassSessionEnrollment


def _count(statement):
    return db.session.scalar(
        select(func.count()).select_from(statement.subquery())
    ) or 0


def _is_institutionally_eligible(student_id):
    return (
        select(Student.id)
        .where(
            Student.id == student_id,
            or_(
                Student.institutional_status.is_(None),
                Student.institutional_status == "ACTIVE",
            ),
        )
        .exists()
    )


def get_at_risk_student_insights(
    *,
    academic_year_id=None,
    semester_id=None,
    department_id=None,
    page=1,
    per_page=50,
    export_all=False,
):
    academic_year, semester, semesters = _resolve_scope(
        academic_year_id,
        semester_id,
    )
    semester_ids = [item.id for item in semesters]
    generated_at = datetime.now(UTC)

    offering_rows = db.session.execute(
        _offering_scope(semester_ids, department_id)
    ).all()
    offering_ids = [row.id for row in offering_rows]

    attendance_by_enrollment = (
        select(
            Enrollment.student_id.label("student_id"),
            Enrollment.id.label("enrollment_id"),
            func.count(ClassSessionEnrollment.id).label("expected_meetings"),
            func.sum(
                case(
                    (Attendance.status.in_(("PRESENT", "LATE")), 1),
                    else_=0,
                )
            ).label("attended_meetings"),
        )
        .select_from(ClassSessionEnrollment)
        .join(
            ClassSession,
            ClassSession.id == ClassSessionEnrollment.class_session_id,
        )
        .join(
            Enrollment,
            Enrollment.id == ClassSessionEnrollment.enrollment_id,
        )
        .outerjoin(
            Attendance,
            and_(
                Attendance.class_session_id == ClassSession.id,
                Attendance.enrollment_id == Enrollment.id,
            ),
        )
        .where(
            ClassSession.offering_id.in_(offering_ids),
            ClassSession.status == "HELD",
            ClassSession.attendance_finalized.is_(True),
            Enrollment.offering_id == ClassSession.offering_id,
            Enrollment.status == "ENROLLED",
            _is_institutionally_eligible(Enrollment.student_id),
        )
        .group_by(Enrollment.student_id, Enrollment.id)
        .cte("risk_attendance_by_enrollment")
    )

    low_attendance_students = (
        select(attendance_by_enrollment.c.student_id.label("student_id"))
        .where(
            attendance_by_enrollment.c.expected_meetings > 0,
            attendance_by_enrollment.c.attended_meetings * 100
            < attendance_by_enrollment.c.expected_meetings
            * DEFAULT_MINIMUM_ATTENDANCE_PERCENTAGE,
            _is_institutionally_eligible(
                attendance_by_enrollment.c.student_id
            ),
        )
        .distinct()
    )

    failed_grade_students = (
        select(Enrollment.student_id.label("student_id"))
        .select_from(CourseGrade)
        .join(Enrollment, Enrollment.id == CourseGrade.enrollment_id)
        .where(
            Enrollment.offering_id.in_(offering_ids),
            Enrollment.status == "ENROLLED",
            CourseGrade.publication_status == "PUBLISHED",
            CourseGrade.result_status == "FAIL",
            _is_institutionally_eligible(Enrollment.student_id),
        )
        .distinct()
    )

    assessment_absence_students = (
        select(Enrollment.student_id.label("student_id"))
        .select_from(AssessmentParticipation)
        .join(
            AssessmentParticipationRoster,
            AssessmentParticipationRoster.id
            == AssessmentParticipation.roster_id,
        )
        .join(
            Assessment,
            Assessment.id == AssessmentParticipationRoster.assessment_id,
        )
        .join(
            Enrollment,
            Enrollment.id == AssessmentParticipation.enrollment_id,
        )
        .where(
            Assessment.offering_id.in_(offering_ids),
            Assessment.offering_id == Enrollment.offering_id,
            Enrollment.status == "ENROLLED",
            AssessmentParticipationRoster.finalized_at.is_not(None),
            AssessmentParticipation.status == "ABSENT",
            _is_institutionally_eligible(Enrollment.student_id),
        )
        .distinct()
    )

    deadline_eligible_assignment_enrollments = (
        select(
            Assignment.id.label("assignment_id"),
            Enrollment.id.label("enrollment_id"),
            Enrollment.student_id.label("student_id"),
        )
        .select_from(Assignment)
        .join(
            Enrollment,
            Enrollment.offering_id == Assignment.offering_id,
        )
        .where(
            Assignment.offering_id.in_(offering_ids),
            Assignment.status == "PUBLISHED",
            Assignment.due_at <= generated_at,
            Enrollment.status == "ENROLLED",
            _enrollment_status_at(
                Enrollment.id,
                Assignment.due_at,
            )
            == "ENROLLED",
        )
        .subquery("deadline_eligible_assignment_enrollments")
    )
    missing_assignment_students = (
        select(
            deadline_eligible_assignment_enrollments.c.student_id.label(
                "student_id"
            )
        )
        .select_from(deadline_eligible_assignment_enrollments)
        .outerjoin(
            AssignmentSubmission,
            and_(
                AssignmentSubmission.assignment_id
                == deadline_eligible_assignment_enrollments.c.assignment_id,
                AssignmentSubmission.student_id
                == deadline_eligible_assignment_enrollments.c.student_id,
            ),
        )
        .where(
            AssignmentSubmission.id.is_(None),
            _is_institutionally_eligible(
                deadline_eligible_assignment_enrollments.c.student_id
            ),
        )
        .distinct()
    )

    risk_student_ids = union(
        low_attendance_students,
        failed_grade_students,
        assessment_absence_students,
        missing_assignment_students,
    ).subquery("at_risk_student_ids")

    total_flagged_students = _count(select(risk_student_ids.c.student_id))
    indicator_student_counts = {
        "low_attendance": _count(low_attendance_students),
        "published_fail_grade": _count(failed_grade_students),
        "missed_assessment": _count(assessment_absence_students),
        "missing_assignment": _count(missing_assignment_students),
    }

    active_enrollment_count = db.session.scalar(
        select(func.count(Enrollment.id)).where(
            Enrollment.offering_id.in_(offering_ids),
            Enrollment.status == "ENROLLED",
            _is_institutionally_eligible(Enrollment.student_id),
        )
    ) or 0
    active_student_count = db.session.scalar(
        select(func.count(func.distinct(Enrollment.student_id))).where(
            Enrollment.offering_id.in_(offering_ids),
            Enrollment.status == "ENROLLED",
            _is_institutionally_eligible(Enrollment.student_id),
        )
    ) or 0
    finalized_session_count = db.session.scalar(
        select(func.count(ClassSession.id)).where(
            ClassSession.offering_id.in_(offering_ids),
            ClassSession.status == "HELD",
            ClassSession.attendance_finalized.is_(True),
        )
    ) or 0
    published_grade_count = db.session.scalar(
        select(func.count(CourseGrade.id))
        .select_from(CourseGrade)
        .join(Enrollment, Enrollment.id == CourseGrade.enrollment_id)
        .where(
            Enrollment.offering_id.in_(offering_ids),
            Enrollment.status == "ENROLLED",
            CourseGrade.publication_status == "PUBLISHED",
            _is_institutionally_eligible(Enrollment.student_id),
        )
    ) or 0
    finalized_roster_count = db.session.scalar(
        select(func.count(AssessmentParticipationRoster.id))
        .select_from(AssessmentParticipationRoster)
        .join(
            Assessment,
            Assessment.id == AssessmentParticipationRoster.assessment_id,
        )
        .where(
            Assessment.offering_id.in_(offering_ids),
            AssessmentParticipationRoster.finalized_at.is_not(None),
        )
    ) or 0
    overdue_assignment_count = db.session.scalar(
        select(func.count(Assignment.id)).where(
            Assignment.offering_id.in_(offering_ids),
            Assignment.status == "PUBLISHED",
            Assignment.due_at <= generated_at,
        )
    ) or 0
    deadline_eligible_assignment_count = _count(
        select(
            deadline_eligible_assignment_enrollments.c.enrollment_id
        )
    )

    offset = (page - 1) * per_page
    student_statement = (
        select(
            Student.id,
            Student.student_id,
            Student.first_name,
            Student.last_name,
        )
        .join(risk_student_ids, risk_student_ids.c.student_id == Student.id)
        .order_by(Student.student_id, Student.id)
    )
    if not export_all:
        student_statement = (
            student_statement.offset(offset).limit(per_page)
        )
    page_students = db.session.execute(student_statement).all()
    student_ids = [row.id for row in page_students]
    students = {
        row.id: {
            "student_id": row.student_id,
            "first_name": row.first_name,
            "last_name": row.last_name,
            "evidence": [],
        }
        for row in page_students
    }

    if student_ids:
        attendance_rows = db.session.execute(
            select(
                attendance_by_enrollment.c.student_id,
                attendance_by_enrollment.c.expected_meetings,
                attendance_by_enrollment.c.attended_meetings,
                Course.course_code,
                Course.course_name,
                CourseOffering.id.label("offering_id"),
                CourseOffering.section_code,
            )
            .select_from(attendance_by_enrollment)
            .join(
                Enrollment,
                Enrollment.id == attendance_by_enrollment.c.enrollment_id,
            )
            .join(CourseOffering, CourseOffering.id == Enrollment.offering_id)
            .join(Course, Course.id == CourseOffering.course_id)
            .where(
                attendance_by_enrollment.c.student_id.in_(student_ids),
                attendance_by_enrollment.c.expected_meetings > 0,
                attendance_by_enrollment.c.attended_meetings * 100
                < attendance_by_enrollment.c.expected_meetings
                * DEFAULT_MINIMUM_ATTENDANCE_PERCENTAGE,
            )
            .order_by(
                Course.course_code,
                CourseOffering.section_code,
                Enrollment.id,
            )
        ).all()
        for row in attendance_rows:
            percentage = round(
                row.attended_meetings / row.expected_meetings * 100,
                2,
            )
            students[row.student_id]["evidence"].append(
                {
                    "indicator": "LOW_ATTENDANCE",
                    "course_code": row.course_code,
                    "course_name": row.course_name,
                    "offering_id": row.offering_id,
                    "section_code": row.section_code,
                    "attendance_rate_pct": percentage,
                    "minimum_required_pct": (
                        DEFAULT_MINIMUM_ATTENDANCE_PERCENTAGE
                    ),
                    "attended_meetings": row.attended_meetings,
                    "expected_meetings": row.expected_meetings,
                }
            )

        grade_rows = db.session.execute(
            select(
                Enrollment.student_id,
                Course.course_code,
                Course.course_name,
                CourseOffering.id.label("offering_id"),
                CourseOffering.section_code,
                CourseGrade.letter_grade,
                CourseGrade.grade_point,
            )
            .select_from(CourseGrade)
            .join(Enrollment, Enrollment.id == CourseGrade.enrollment_id)
            .join(CourseOffering, CourseOffering.id == Enrollment.offering_id)
            .join(Course, Course.id == CourseOffering.course_id)
            .where(
                Enrollment.student_id.in_(student_ids),
                Enrollment.offering_id.in_(offering_ids),
                Enrollment.status == "ENROLLED",
                CourseGrade.publication_status == "PUBLISHED",
                CourseGrade.result_status == "FAIL",
                _is_institutionally_eligible(Enrollment.student_id),
            )
            .order_by(
                Course.course_code,
                CourseOffering.section_code,
                CourseGrade.created_at,
            )
        ).all()
        for row in grade_rows:
            students[row.student_id]["evidence"].append(
                {
                    "indicator": "PUBLISHED_FAIL_GRADE",
                    "course_code": row.course_code,
                    "course_name": row.course_name,
                    "offering_id": row.offering_id,
                    "section_code": row.section_code,
                    "result_status": "FAIL",
                    "letter_grade": row.letter_grade,
                    "grade_point": row.grade_point,
                }
            )

        absence_rows = db.session.execute(
            select(
                Enrollment.student_id,
                Course.course_code,
                Course.course_name,
                Assessment.id.label("assessment_id"),
                Assessment.assessment_name,
                Assessment.assessment_date,
                CourseOffering.id.label("offering_id"),
                CourseOffering.section_code,
            )
            .select_from(AssessmentParticipation)
            .join(
                AssessmentParticipationRoster,
                AssessmentParticipationRoster.id
                == AssessmentParticipation.roster_id,
            )
            .join(
                Assessment,
                Assessment.id == AssessmentParticipationRoster.assessment_id,
            )
            .join(
                Enrollment,
                Enrollment.id == AssessmentParticipation.enrollment_id,
            )
            .join(CourseOffering, CourseOffering.id == Enrollment.offering_id)
            .join(Course, Course.id == CourseOffering.course_id)
            .where(
                Enrollment.student_id.in_(student_ids),
                Enrollment.offering_id.in_(offering_ids),
                Assessment.offering_id == Enrollment.offering_id,
                Enrollment.status == "ENROLLED",
                AssessmentParticipationRoster.finalized_at.is_not(None),
                AssessmentParticipation.status == "ABSENT",
                _is_institutionally_eligible(Enrollment.student_id),
            )
            .order_by(
                Assessment.assessment_date,
                Assessment.assessment_name,
                Assessment.id,
            )
        ).all()
        for row in absence_rows:
            students[row.student_id]["evidence"].append(
                {
                    "indicator": "MISSED_ASSESSMENT",
                    "course_code": row.course_code,
                    "course_name": row.course_name,
                    "offering_id": row.offering_id,
                    "section_code": row.section_code,
                    "assessment_id": row.assessment_id,
                    "assessment_name": row.assessment_name,
                    "assessment_date": row.assessment_date,
                    "participation_status": "ABSENT",
                }
            )

        missing_assignment_rows = db.session.execute(
            select(
                Enrollment.student_id,
                Course.course_code,
                Course.course_name,
                Assignment.id.label("assignment_id"),
                Assignment.title,
                Assignment.due_at,
                CourseOffering.id.label("offering_id"),
                CourseOffering.section_code,
            )
            .select_from(deadline_eligible_assignment_enrollments)
            .join(
                Enrollment,
                Enrollment.id
                == deadline_eligible_assignment_enrollments.c.enrollment_id,
            )
            .join(
                Assignment,
                Assignment.id
                == deadline_eligible_assignment_enrollments.c.assignment_id,
            )
            .join(CourseOffering, CourseOffering.id == Enrollment.offering_id)
            .join(Course, Course.id == CourseOffering.course_id)
            .outerjoin(
                AssignmentSubmission,
                and_(
                    AssignmentSubmission.assignment_id == Assignment.id,
                    AssignmentSubmission.student_id == Enrollment.student_id,
                ),
            )
            .where(
                Enrollment.student_id.in_(student_ids),
                AssignmentSubmission.id.is_(None),
            )
            .order_by(Assignment.due_at, Assignment.title, Assignment.id)
        ).all()
        for row in missing_assignment_rows:
            students[row.student_id]["evidence"].append(
                {
                    "indicator": "MISSING_OVERDUE_ASSIGNMENT",
                    "course_code": row.course_code,
                    "course_name": row.course_name,
                    "offering_id": row.offering_id,
                    "section_code": row.section_code,
                    "assignment_id": row.assignment_id,
                    "assignment_title": row.title,
                    "assignment_due_at": row.due_at,
                }
            )

    total_pages = (
        (total_flagged_students + per_page - 1) // per_page
        if total_flagged_students
        else 0
    )

    return {
        "generated_at": generated_at,
        "filters": {
            "academic_year_id": academic_year.id,
            "academic_year_name": academic_year.name,
            "semester_id": semester.id if semester else None,
            "semester_name": semester.semester_name if semester else None,
            "department_id": department_id,
            "period_start": (
                min(item.start_date for item in semesters)
                if semesters
                else None
            ),
            "period_end": (
                max(item.end_date for item in semesters)
                if semesters
                else None
            ),
        },
        "summary": {
            "evaluated_students": active_student_count,
            "flagged_students": total_flagged_students,
        },
        "indicator_student_counts": indicator_student_counts,
        "data_coverage": {
            "active_course_enrollments": active_enrollment_count,
            "active_students": active_student_count,
            "finalized_class_sessions": finalized_session_count,
            "published_course_grades": published_grade_count,
            "finalized_assessment_rosters": finalized_roster_count,
            "overdue_published_assignments": overdue_assignment_count,
            "deadline_eligible_assignment_enrollments": (
                deadline_eligible_assignment_count
            ),
        },
        "pagination": {
            "page": page,
            "per_page": per_page,
            "total_records": total_flagged_students,
            "total_pages": total_pages,
            "has_next": page < total_pages,
            "has_previous": page > 1,
        },
        "students": list(students.values()),
        "methodology": [
            "Indicators are staff-review prompts, not a prediction, diagnosis, or definitive judgment; no combined risk score is calculated.",
            "Only institutionally ACTIVE students and legacy students with unknown status are evaluated when they have a current ENROLLED record in the selected offering scope.",
            "Low attendance means a rate below 75% in finalized held class-session registers for an offering; legacy date-only attendance is excluded.",
            "Published FAIL course grades are evidence; draft, unpublished, and INCOMPLETE grades do not trigger this indicator.",
            "An absent assessment indicator requires ABSENT in a finalized roster; PENDING and EXCUSED never count as absence.",
            "A missing assignment requires a published assignment past its deadline, no submission row, and a recorded ENROLLED status effective at the deadline. Pairs without a recorded enrollment status at that time are excluded rather than inferred.",
            "A student appears when at least one indicator has evidence. Zero source coverage means that signal is unavailable, not proof of no risk.",
        ],
    }
