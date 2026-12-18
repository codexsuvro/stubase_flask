from datetime import UTC, date, datetime
from decimal import Decimal
from types import SimpleNamespace

from sqlalchemy import and_, case, func, select

from app.assignments.models import Assignment, AssignmentSubmission
from app.extensions import db
from app.models.academic_year import AcademicYear
from app.models.attendance import Attendance
from app.models.course import Course
from app.models.course_grade import CourseGrade
from app.models.course_offering import CourseOffering
from app.models.enrollment import Enrollment
from app.models.enrollment_status_history import EnrollmentStatusHistory
from app.models.semester import Semester
from app.models.course_waitlist import CourseWaitlist
from app.timetable.models import ClassSession, ClassSessionEnrollment


class KpiPeriodError(Exception):
    pass


ZERO = Decimal("0")


def _enrollment_status_at(enrollment_id, effective_at):
    return (
        select(EnrollmentStatusHistory.new_status)
        .where(
            EnrollmentStatusHistory.enrollment_id == enrollment_id,
            EnrollmentStatusHistory.effective_at <= effective_at,
        )
        .order_by(
            EnrollmentStatusHistory.effective_at.desc(),
            EnrollmentStatusHistory.created_at.desc(),
            EnrollmentStatusHistory.id.desc(),
        )
        .limit(1)
        .scalar_subquery()
    )


def _resolve_scope(academic_year_id, semester_id):
    academic_year = None
    semester = None
    if semester_id is not None:
        semester_row = db.session.execute(
            select(
                Semester.id,
                Semester.academic_year_id,
                Semester.semester_number,
                Semester.semester_name,
                Semester.start_date,
                Semester.end_date,
                Semester.status.label("semester_status"),
                AcademicYear.name,
                AcademicYear.start_date.label("academic_year_start_date"),
                AcademicYear.end_date.label("academic_year_end_date"),
                AcademicYear.status.label("academic_year_status"),
            )
            .join(AcademicYear, AcademicYear.id == Semester.academic_year_id)
            .where(Semester.id == semester_id)
        ).one_or_none()
        if semester_row is None:
            raise KpiPeriodError("Semester not found.")
        academic_year = SimpleNamespace(
            id=semester_row.academic_year_id,
            name=semester_row.name,
            start_date=semester_row.academic_year_start_date,
            end_date=semester_row.academic_year_end_date,
            status=semester_row.academic_year_status,
        )
        semester = SimpleNamespace(
            id=semester_row.id,
            academic_year_id=semester_row.academic_year_id,
            semester_number=semester_row.semester_number,
            semester_name=semester_row.semester_name,
            start_date=semester_row.start_date,
            end_date=semester_row.end_date,
            status=semester_row.semester_status,
        )
        if (
            academic_year_id is not None
            and academic_year_id != academic_year.id
        ):
            raise KpiPeriodError(
                "The semester does not belong to the specified academic year."
            )
        semesters = [semester]
    elif academic_year_id is not None:
        academic_year_row = db.session.execute(
            select(
                AcademicYear.id,
                AcademicYear.name,
                AcademicYear.start_date,
                AcademicYear.end_date,
                AcademicYear.status,
            ).where(AcademicYear.id == academic_year_id)
        ).one_or_none()
        if academic_year_row is None:
            raise KpiPeriodError("Academic year not found.")
        academic_year = SimpleNamespace(**academic_year_row._mapping)
        semester_rows = db.session.execute(
            select(
                Semester.id,
                Semester.academic_year_id,
                Semester.semester_number,
                Semester.semester_name,
                Semester.start_date,
                Semester.end_date,
                Semester.status,
            )
            .where(Semester.academic_year_id == academic_year.id)
            .order_by(Semester.semester_number)
        ).all()
        semesters = [
            SimpleNamespace(**row._mapping)
            for row in semester_rows
        ]
    else:
        active_rows = db.session.execute(
            select(
                Semester.id,
                Semester.academic_year_id,
                Semester.semester_number,
                Semester.semester_name,
                Semester.start_date,
                Semester.end_date,
                Semester.status.label("semester_status"),
                AcademicYear.name,
                AcademicYear.start_date.label("academic_year_start_date"),
                AcademicYear.end_date.label("academic_year_end_date"),
                AcademicYear.status.label("academic_year_status"),
            )
            .join(AcademicYear, AcademicYear.id == Semester.academic_year_id)
            .where(
                Semester.status == "ACTIVE",
                AcademicYear.status == "ACTIVE",
            )
            .order_by(Semester.start_date, Semester.id)
        ).all()
        active_semesters = [
            SimpleNamespace(
                id=row.id,
                academic_year_id=row.academic_year_id,
                semester_number=row.semester_number,
                semester_name=row.semester_name,
                start_date=row.start_date,
                end_date=row.end_date,
                status=row.semester_status,
            )
            for row in active_rows
        ]
        current_semesters = [
            item
            for item in active_semesters
            if item.start_date <= date.today() <= item.end_date
        ]
        if len(current_semesters) == 1:
            semester = current_semesters[0]
        elif len(active_semesters) == 1:
            semester = active_semesters[0]
        else:
            raise KpiPeriodError(
                "An unambiguous active semester could not be determined. "
                "Specify academic_year_id or semester_id."
            )
        selected_row = next(
            row for row in active_rows
            if row.id == semester.id
        )
        academic_year = SimpleNamespace(
            id=selected_row.academic_year_id,
            name=selected_row.name,
            start_date=selected_row.academic_year_start_date,
            end_date=selected_row.academic_year_end_date,
            status=selected_row.academic_year_status,
        )
        semesters = [semester]

    return academic_year, semester, semesters


def _offering_scope(semester_ids, department_id=None):
    statement = (
        select(CourseOffering.id, CourseOffering.semester_id)
        .join(Semester, Semester.id == CourseOffering.semester_id)
        .join(Course, Course.id == CourseOffering.course_id)
        .where(CourseOffering.semester_id.in_(semester_ids))
    )
    if department_id is not None:
        statement = statement.where(Course.department_id == department_id)
    return statement


def get_academic_kpis(
    *,
    academic_year_id=None,
    semester_id=None,
    department_id=None,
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
    semester_by_offering = {row.id: row.semester_id for row in offering_rows}

    active_enrollments = []
    if offering_ids:
        active_enrollments = list(
            db.session.execute(
                select(Enrollment.id, Enrollment.student_id, Enrollment.offering_id)
                .where(
                    Enrollment.offering_id.in_(offering_ids),
                    Enrollment.status == "ENROLLED",
                )
            ).all()
        )
    active_course_enrollments = len(active_enrollments)
    active_student_headcount = len(
        {row.student_id for row in active_enrollments}
    )

    enrollment_intake_by_month = []
    if offering_ids:
        month_expression = func.date_trunc(
            "month",
            Enrollment.created_at,
            "UTC",
        )
        intake_rows = db.session.execute(
            select(
                month_expression.label("month_start"),
                func.count(Enrollment.id).label("enrollment_count"),
            )
            .where(Enrollment.offering_id.in_(offering_ids))
            .group_by(month_expression)
            .order_by(month_expression)
        ).all()
        monthly_counts = {
            (row.month_start.year, row.month_start.month): row.enrollment_count
            for row in intake_rows
        }
        if monthly_counts:
            year, month = min(monthly_counts)
            last_month = max(monthly_counts)
            while (year, month) <= last_month:
                enrollment_intake_by_month.append(
                    {
                        "month": f"{year:04d}-{month:02d}",
                        "enrollment_count": monthly_counts.get(
                            (year, month),
                            0,
                        ),
                    }
                )
                if month == 12:
                    year += 1
                    month = 1
                else:
                    month += 1

    semester_enrollment_counts = {
        item.id: {"enrollments": 0, "students": set()}
        for item in semesters
    }
    for enrollment in active_enrollments:
        scoped_semester_id = semester_by_offering[enrollment.offering_id]
        counts = semester_enrollment_counts[scoped_semester_id]
        counts["enrollments"] += 1
        counts["students"].add(enrollment.student_id)

    eligible_offering_ids = []
    offering_capacity = 0
    if offering_ids:
        eligible_offerings = db.session.execute(
            select(CourseOffering.id, CourseOffering.capacity).where(
                CourseOffering.id.in_(offering_ids),
                CourseOffering.status.in_(("OPEN", "CLOSED")),
            )
        ).all()
        eligible_offering_ids = [item.id for item in eligible_offerings]
        offering_capacity = sum(item.capacity for item in eligible_offerings)
    eligible_offering_id_set = set(eligible_offering_ids)
    fill_count = sum(
        1
        for row in active_enrollments
        if row.offering_id in eligible_offering_id_set
    )

    waiting_list_entries = 0
    if offering_ids:
        waiting_list_entries = db.session.scalar(
            select(func.count(CourseWaitlist.id)).where(
                CourseWaitlist.offering_id.in_(offering_ids),
                CourseWaitlist.status == "WAITING",
            )
        ) or 0

    session_stats_statement = (
        select(
            func.coalesce(
                func.sum(
                    case(
                        (
                            and_(
                                ClassSession.status == "HELD",
                                ClassSession.attendance_finalized.is_(True),
                            ),
                            1,
                        ),
                        else_=0,
                    )
                ),
                0,
            ).label("finalized_sessions"),
            func.coalesce(
                func.sum(
                    case(
                        (
                            and_(
                                ClassSession.status == "HELD",
                                ClassSession.attendance_finalized.is_(False),
                            ),
                            1,
                        ),
                        else_=0,
                    )
                ),
                0,
            ).label("held_unfinalized_sessions"),
            func.coalesce(
                func.sum(
                    case(
                        (ClassSession.status == "SCHEDULED", 1),
                        else_=0,
                    )
                ),
                0,
            ).label("scheduled_sessions"),
        )
        .select_from(ClassSession)
        .join(CourseOffering, ClassSession.offering_id == CourseOffering.id)
        .join(Course, CourseOffering.course_id == Course.id)
        .where(CourseOffering.semester_id.in_(semester_ids))
    )
    if department_id is not None:
        session_stats_statement = session_stats_statement.where(
            Course.department_id == department_id
        )
    session_stats = db.session.execute(
        session_stats_statement
    ).one()
    finalized_sessions_count = int(session_stats.finalized_sessions)
    held_unfinalized_sessions = int(
        session_stats.held_unfinalized_sessions
    )
    scheduled_sessions = int(session_stats.scheduled_sessions)

    finalized_session_scope = (
        select(ClassSession.id)
        .join(CourseOffering, ClassSession.offering_id == CourseOffering.id)
        .join(Course, CourseOffering.course_id == Course.id)
        .where(
            ClassSession.status == "HELD",
            ClassSession.attendance_finalized.is_(True),
            CourseOffering.semester_id.in_(semester_ids),
        )
    )
    if department_id is not None:
        finalized_session_scope = finalized_session_scope.where(
            Course.department_id == department_id
        )
    finalized_session_subquery = finalized_session_scope.subquery(
        "finalized_session_ids"
    )

    expected_student_meetings = db.session.scalar(
        select(func.count(ClassSessionEnrollment.id))
        .select_from(ClassSessionEnrollment)
        .join(
            finalized_session_subquery,
            finalized_session_subquery.c.id
            == ClassSessionEnrollment.class_session_id,
        )
    ) or 0

    attendance_stats_statement = (
        select(
            func.coalesce(func.count(Attendance.id), 0),
            func.coalesce(
                func.sum(
                    case((Attendance.status == "PRESENT", 1), else_=0)
                ),
                0,
            ),
            func.coalesce(
                func.sum(
                    case((Attendance.status == "LATE", 1), else_=0)
                ),
                0,
            ),
            func.coalesce(
                func.sum(
                    case((Attendance.status == "ABSENT", 1), else_=0)
                ),
                0,
            ),
        )
        .select_from(Attendance)
        .join(ClassSession, Attendance.class_session_id == ClassSession.id)
        .join(CourseOffering, ClassSession.offering_id == CourseOffering.id)
        .join(Course, CourseOffering.course_id == Course.id)
        .where(
            ClassSession.status == "HELD",
            ClassSession.attendance_finalized.is_(True),
            CourseOffering.semester_id.in_(semester_ids),
        )
    )
    if department_id is not None:
        attendance_stats_statement = attendance_stats_statement.where(
            Course.department_id == department_id
        )
    attendance_stats = db.session.execute(
        attendance_stats_statement
    ).one()
    attendance_record_count = int(attendance_stats[0])
    present_meetings = int(attendance_stats[1])
    late_meetings = int(attendance_stats[2])
    absent_meetings = int(attendance_stats[3])

    published_grades = []
    if offering_ids:
        published_grades = list(
            db.session.execute(
                select(
                    CourseGrade.result_status,
                    CourseGrade.letter_grade,
                    CourseGrade.grade_point,
                    Course.credits,
                )
                .join(Enrollment, Enrollment.id == CourseGrade.enrollment_id)
                .join(
                    CourseOffering,
                    CourseOffering.id == Enrollment.offering_id,
                )
                .join(Course, Course.id == CourseOffering.course_id)
                .where(
                    CourseOffering.id.in_(offering_ids),
                    CourseGrade.publication_status == "PUBLISHED",
                )
            ).all()
        )
    letter_grade_counts = {}
    for row in published_grades:
        if (
            row.result_status in {"PASS", "FAIL"}
            and row.letter_grade is not None
        ):
            letter_grade_counts[row.letter_grade] = (
                letter_grade_counts.get(row.letter_grade, 0) + 1
            )
    letter_grade_total = sum(letter_grade_counts.values())
    published_grade_distribution = [
        {
            "letter_grade": letter_grade,
            "grade_count": grade_count,
            "percentage": round(grade_count / letter_grade_total * 100, 2),
        }
        for letter_grade, grade_count in sorted(letter_grade_counts.items())
    ]
    pass_count = sum(row.result_status == "PASS" for row in published_grades)
    fail_count = sum(row.result_status == "FAIL" for row in published_grades)
    incomplete_count = sum(
        row.result_status == "INCOMPLETE" for row in published_grades
    )
    gpa_rows = [
        row
        for row in published_grades
        if row.result_status in {"PASS", "FAIL"}
    ]
    gpa_credits = sum(row.credits for row in gpa_rows)
    gpa_weighted_points = sum(
        (
            Decimal(str(row.grade_point)) * row.credits
            for row in gpa_rows
        ),
        ZERO,
    )
    term_gpa = (
        (gpa_weighted_points / gpa_credits).quantize(Decimal("0.01"))
        if gpa_credits
        else None
    )
    conclusive_grades = pass_count + fail_count

    ended_assignments = []
    if offering_ids:
        ended_assignments = list(
            db.session.execute(
                select(Assignment.id, Assignment.offering_id).where(
                    Assignment.offering_id.in_(offering_ids),
                    Assignment.status == "PUBLISHED",
                    Assignment.due_at <= generated_at,
                )
            ).all()
        )
    assignment_ids = [item.id for item in ended_assignments]
    eligible_submission_pairs = 0
    deadline_eligible_enrollments = None
    if assignment_ids:
        deadline_eligible_enrollments = (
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
                Assignment.id.in_(assignment_ids),
                _enrollment_status_at(
                    Enrollment.id,
                    Assignment.due_at,
                )
                == "ENROLLED",
            )
            .subquery("deadline_eligible_assignment_enrollments")
        )
        eligible_submission_pairs = (
            db.session.scalar(
                select(func.count()).select_from(
                    deadline_eligible_enrollments
                )
            )
            or 0
        )
    submitted_count = 0
    late_submission_count = 0
    if deadline_eligible_enrollments is not None:
        submission_rows = db.session.execute(
            select(
                func.count(AssignmentSubmission.id),
                func.coalesce(
                    func.sum(
                        case(
                            (AssignmentSubmission.is_late.is_(True), 1),
                            else_=0,
                        )
                    ),
                    0,
                ),
            )
            .select_from(deadline_eligible_enrollments)
            .join(
                AssignmentSubmission,
                and_(
                    AssignmentSubmission.assignment_id
                    == deadline_eligible_enrollments.c.assignment_id,
                    AssignmentSubmission.student_id
                    == deadline_eligible_enrollments.c.student_id,
                ),
            )
        ).one()
        submitted_count = int(submission_rows[0] or 0)
        late_submission_count = int(submission_rows[1] or 0)
    on_time_submission_count = submitted_count - late_submission_count
    missing_submission_count = max(
        eligible_submission_pairs - submitted_count,
        0,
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
        "metrics": {
            "active_student_headcount": active_student_headcount,
            "active_course_enrollments": active_course_enrollments,
            "offering_enrolled_seats": fill_count,
            "offering_capacity": offering_capacity,
            "offering_fill_rate_pct": (
                round(fill_count / offering_capacity * 100, 2)
                if offering_capacity
                else None
            ),
            "waiting_list_entries": waiting_list_entries,
            "finalized_class_sessions": finalized_sessions_count,
            "held_unfinalized_class_sessions": held_unfinalized_sessions,
            "scheduled_class_sessions": scheduled_sessions,
            "expected_student_meetings": expected_student_meetings,
            "recorded_student_meetings": attendance_record_count,
            "attendance_records_coverage_pct": (
                round(
                    attendance_record_count / expected_student_meetings * 100,
                    2,
                )
                if expected_student_meetings
                else None
            ),
            "present_student_meetings": present_meetings,
            "late_student_meetings": late_meetings,
            "absent_student_meetings": absent_meetings,
            "attendance_rate_pct": (
                round(
                    (present_meetings + late_meetings)
                    / expected_student_meetings
                    * 100,
                    2,
                )
                if expected_student_meetings
                else None
            ),
            "on_time_attendance_rate_pct": (
                round(
                    present_meetings / expected_student_meetings * 100,
                    2,
                )
                if expected_student_meetings
                else None
            ),
            "published_course_grades": len(published_grades),
            "pass_count": pass_count,
            "fail_count": fail_count,
            "conclusive_grade_count": conclusive_grades,
            "incomplete_grade_count": incomplete_count,
            "course_pass_rate_pct": (
                round(pass_count / conclusive_grades * 100, 2)
                if conclusive_grades
                else None
            ),
            "term_gpa": term_gpa,
            "gpa_weighted_points": gpa_weighted_points,
            "gpa_credits_included": gpa_credits,
            "assignments_due_with_deadline_passed": len(ended_assignments),
            "eligible_assignment_submissions": eligible_submission_pairs,
            "on_time_assignment_submissions": on_time_submission_count,
            "late_assignment_submissions": late_submission_count,
            "missing_assignment_submissions": missing_submission_count,
            "assignment_on_time_rate_pct": (
                round(
                    on_time_submission_count / eligible_submission_pairs * 100,
                    2,
                )
                if eligible_submission_pairs
                else None
            ),
            "assignment_late_rate_pct": (
                round(
                    late_submission_count / eligible_submission_pairs * 100,
                    2,
                )
                if eligible_submission_pairs
                else None
            ),
            "assignment_missing_rate_pct": (
                round(
                    missing_submission_count / eligible_submission_pairs * 100,
                    2,
                )
                if eligible_submission_pairs
                else None
            ),
        },
        "current_enrollments_by_semester": [
            {
                "semester_id": item.id,
                "semester_name": item.semester_name,
                "semester_number": item.semester_number,
                "active_course_enrollments": semester_enrollment_counts[
                    item.id
                ]["enrollments"],
                "active_student_headcount": len(
                    semester_enrollment_counts[item.id]["students"]
                ),
            }
            for item in semesters
        ],
        "enrollment_intake_by_month": enrollment_intake_by_month,
        "published_grade_distribution": published_grade_distribution,
        "methodology": [
            "Current enrollment headcounts use records marked ENROLLED now. Assignment denominators use the latest recorded enrollment status effective at each deadline; pairs without a status event by that time are excluded.",
            "Enrollment intake counts all enrollment records by UTC creation month for offerings in scope; it is gross intake, not historical active enrollment.",
            "Attendance uses held class sessions with finalized registers and the enrollment snapshot captured when the session was marked held.",
            "Legacy date-only attendance is retained but excluded from class-meeting attendance rates.",
            "Course outcomes use published grades only; INCOMPLETE is reported separately and excluded from pass-rate and GPA denominators.",
            "Grade distribution includes published PASS and FAIL grades with a non-null letter grade; INCOMPLETE grades are excluded from letter-grade buckets.",
            "Term GPA is credit-weighted across published PASS and FAIL grades; repeat attempts are counted as separate enrollments.",
            "Assignment denominators include enrollment/student pairs recorded as ENROLLED at the deadline for published assignments whose deadlines have passed; missing means no submission for an eligible pair.",
        ],
    }
