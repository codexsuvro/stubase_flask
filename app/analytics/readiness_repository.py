from datetime import UTC, datetime

from sqlalchemy import func, select

from app.extensions import db
from app.models.academic_year import AcademicYear
from app.models.assessment import Assessment
from app.models.assessment_participation import (
    AssessmentParticipation,
    AssessmentParticipationRoster,
)
from app.models.attendance import Attendance
from app.models.course_grade import CourseGrade
from app.models.enrollment import Enrollment
from app.models.enrollment_status_history import EnrollmentStatusHistory
from app.models.semester import Semester
from app.models.student import Student
from app.models.student_lifecycle_event import StudentLifecycleEvent
from app.timetable.models import ClassSession, ClassSessionEnrollment
from app.student_lifecycle.outcomes import get_dropout_outcome_contract


def _count(statement):
    return db.session.scalar(statement) or 0


def _date_phase(start_date, end_date, today):
    if today < start_date:
        return "NOT_STARTED"
    if today > end_date:
        return "ENDED"
    return "IN_PROGRESS"


def _calendar_readiness(today):
    academic_years = db.session.scalars(
        select(AcademicYear).order_by(
            AcademicYear.start_date,
            AcademicYear.name,
        )
    ).all()
    periods = []
    findings = []
    active_years = [
        academic_year
        for academic_year in academic_years
        if academic_year.status == "ACTIVE"
    ]

    if len(active_years) > 1:
        findings.append(
            {
                "code": "MULTIPLE_ACTIVE_ACADEMIC_YEARS",
                "message": (
                    "More than one academic year is marked ACTIVE; confirm "
                    "the authoritative year before term-based reporting."
                ),
                "severity": "ERROR",
                "academic_year_name": None,
                "semester_name": None,
            }
        )

    for academic_year in academic_years:
        semesters = sorted(
            academic_year.semesters,
            key=lambda item: (item.start_date, item.semester_number),
        )
        periods.append(
            {
                "academic_year_name": academic_year.name,
                "academic_year_status": academic_year.status,
                "academic_year_start_date": academic_year.start_date,
                "academic_year_end_date": academic_year.end_date,
                "academic_year_date_phase": _date_phase(
                    academic_year.start_date,
                    academic_year.end_date,
                    today,
                ),
                "semesters": [
                    {
                        "semester_name": semester.semester_name,
                        "semester_status": semester.status,
                        "start_date": semester.start_date,
                        "end_date": semester.end_date,
                        "date_phase": _date_phase(
                            semester.start_date,
                            semester.end_date,
                            today,
                        ),
                    }
                    for semester in semesters
                ],
            }
        )

        if (
            academic_year.status == "PLANNED"
            and academic_year.start_date <= today
        ):
            findings.append(
                {
                    "code": "PLANNED_ACADEMIC_YEAR_DATE_REACHED",
                    "message": (
                        f"Academic year {academic_year.name} is PLANNED, "
                        f"but its date range has started "
                        f"({academic_year.start_date.isoformat()} to "
                        f"{academic_year.end_date.isoformat()})."
                    ),
                    "severity": "INFO",
                    "academic_year_name": academic_year.name,
                    "semester_name": None,
                }
            )
        elif (
            academic_year.status == "COMPLETED"
            and academic_year.end_date > today
        ):
            findings.append(
                {
                    "code": "COMPLETED_ACADEMIC_YEAR_BEFORE_END_DATE",
                    "message": (
                        f"Academic year {academic_year.name} is COMPLETED, "
                        f"but its end date "
                        f"({academic_year.end_date.isoformat()}) is in the "
                        "future."
                    ),
                    "severity": "ERROR",
                    "academic_year_name": academic_year.name,
                    "semester_name": None,
                }
            )

        active_semesters = [
            semester
            for semester in semesters
            if semester.status == "ACTIVE"
        ]
        if len(active_semesters) > 1:
            findings.append(
                {
                    "code": "MULTIPLE_ACTIVE_SEMESTERS",
                    "message": (
                        f"Academic year {academic_year.name} has multiple "
                        "ACTIVE semesters."
                    ),
                    "severity": "ERROR",
                    "academic_year_name": academic_year.name,
                    "semester_name": None,
                }
            )

        for semester in semesters:
            if (
                semester.status == "ACTIVE"
                and academic_year.status != "ACTIVE"
            ):
                findings.append(
                    {
                        "code": "ACTIVE_SEMESTER_UNDER_INACTIVE_YEAR",
                        "message": (
                            f"Semester {semester.semester_name} is ACTIVE "
                            f"under academic year {academic_year.name}, "
                            f"which is {academic_year.status}."
                        ),
                        "severity": "ERROR",
                        "academic_year_name": academic_year.name,
                        "semester_name": semester.semester_name,
                    }
                )
            elif (
                semester.status == "PLANNED"
                and semester.start_date <= today
            ):
                findings.append(
                    {
                        "code": "PLANNED_SEMESTER_DATE_REACHED",
                        "message": (
                            f"Semester {semester.semester_name} in "
                            f"{academic_year.name} is PLANNED, but its "
                            f"date range has started "
                            f"({semester.start_date.isoformat()} to "
                            f"{semester.end_date.isoformat()})."
                        ),
                        "severity": "INFO",
                        "academic_year_name": academic_year.name,
                        "semester_name": semester.semester_name,
                    }
                )
            elif (
                semester.status == "COMPLETED"
                and semester.end_date > today
            ):
                findings.append(
                    {
                        "code": "COMPLETED_SEMESTER_BEFORE_END_DATE",
                        "message": (
                            f"Semester {semester.semester_name} in "
                            f"{academic_year.name} is COMPLETED, but its "
                            f"end date ({semester.end_date.isoformat()}) "
                            "is in the future."
                        ),
                        "severity": "ERROR",
                        "academic_year_name": academic_year.name,
                        "semester_name": semester.semester_name,
                    }
                )

    return {
        "status": (
            "REVIEW_REQUIRED"
            if any(finding["severity"] == "ERROR" for finding in findings)
            else "NO_KNOWN_MISMATCHES"
        ),
        "as_of_date": today,
        "periods": periods,
        "findings": findings,
    }


def get_analytics_data_readiness():
    today = datetime.now(UTC).date()
    academic_year_count = _count(
        select(func.count(AcademicYear.id))
    )
    semester_count = _count(select(func.count(Semester.id)))
    student_count = _count(select(func.count(Student.id)))
    students_with_known_status = _count(
        select(func.count(Student.id)).where(
            Student.institutional_status.is_not(None)
        )
    )
    lifecycle_event_count = _count(
        select(func.count(StudentLifecycleEvent.id))
    )
    students_with_lifecycle_history = _count(
        select(
            func.count(func.distinct(StudentLifecycleEvent.student_id))
        )
    )
    enrollment_count = _count(select(func.count(Enrollment.id)))
    enrollment_history_event_count = _count(
        select(func.count(EnrollmentStatusHistory.id))
    )
    enrollments_with_status_history = _count(
        select(
            func.count(func.distinct(EnrollmentStatusHistory.enrollment_id))
        )
    )
    enrollments_with_initial_history = _count(
        select(
            func.count(func.distinct(EnrollmentStatusHistory.enrollment_id))
        ).where(EnrollmentStatusHistory.previous_status.is_(None))
    )
    class_session_count = _count(
        select(func.count(ClassSession.id))
    )
    finalized_held_sessions = _count(
        select(func.count(ClassSession.id)).where(
            ClassSession.status == "HELD",
            ClassSession.attendance_finalized.is_(True),
        )
    )
    finalized_attendance_record_count = _count(
        select(func.count(Attendance.id))
        .join(ClassSession, Attendance.class_session_id == ClassSession.id)
        .where(
            ClassSession.status == "HELD",
            ClassSession.attendance_finalized.is_(True),
        )
    )
    finalized_attendance_roster_count = _count(
        select(func.count(ClassSessionEnrollment.id))
        .join(
            ClassSession,
            ClassSessionEnrollment.class_session_id == ClassSession.id,
        )
        .where(
            ClassSession.status == "HELD",
            ClassSession.attendance_finalized.is_(True),
        )
    )
    held_unfinalized_sessions = _count(
        select(func.count(ClassSession.id)).where(
            ClassSession.status == "HELD",
            ClassSession.attendance_finalized.is_(False),
        )
    )
    scheduled_past_sessions = _count(
        select(func.count(ClassSession.id)).where(
            ClassSession.status == "SCHEDULED",
            ClassSession.session_date < today,
        )
    )
    assessment_count = _count(
        select(func.count(Assessment.id))
    )
    roster_count = _count(
        select(func.count(AssessmentParticipationRoster.id))
    )
    finalized_roster_count = _count(
        select(func.count(AssessmentParticipationRoster.id)).where(
            AssessmentParticipationRoster.finalized_at.is_not(None)
        )
    )
    finalized_assessment_participant_count = _count(
        select(func.count(AssessmentParticipation.id))
        .join(
            AssessmentParticipationRoster,
            AssessmentParticipation.roster_id
            == AssessmentParticipationRoster.id,
        )
        .where(AssessmentParticipationRoster.finalized_at.is_not(None))
    )
    assessments_without_roster = _count(
        select(func.count(Assessment.id))
        .outerjoin(
            AssessmentParticipationRoster,
            AssessmentParticipationRoster.assessment_id == Assessment.id,
        )
        .where(AssessmentParticipationRoster.id.is_(None))
    )
    pending_roster_entries = _count(
        select(func.count(AssessmentParticipation.id))
        .join(
            AssessmentParticipationRoster,
            AssessmentParticipationRoster.id
            == AssessmentParticipation.roster_id,
        )
        .where(
            AssessmentParticipationRoster.finalized_at.is_(None),
            AssessmentParticipation.status == "PENDING",
        )
    )
    published_grade_count = _count(
        select(func.count(CourseGrade.id)).where(
            CourseGrade.publication_status == "PUBLISHED"
        )
    )
    draft_grade_count = _count(
        select(func.count(CourseGrade.id)).where(
            CourseGrade.publication_status == "DRAFT"
        )
    )

    return {
        "generated_at": datetime.now(UTC),
        "calendar": _calendar_readiness(today),
        "coverage": {
            "academic_years": academic_year_count,
            "semesters": semester_count,
            "students": student_count,
            "students_with_known_institutional_status": (
                students_with_known_status
            ),
            "student_lifecycle_events": lifecycle_event_count,
            "students_with_lifecycle_history": (
                students_with_lifecycle_history
            ),
            "enrollments": enrollment_count,
            "enrollments_with_status_history": (
                enrollments_with_status_history
            ),
            "enrollments_with_initial_status_event": (
                enrollments_with_initial_history
            ),
            "enrollment_status_events": enrollment_history_event_count,
            "class_sessions": class_session_count,
            "finalized_held_class_sessions": finalized_held_sessions,
            "finalized_attendance_roster_entries": (
                finalized_attendance_roster_count
            ),
            "attendance_records_in_finalized_sessions": (
                finalized_attendance_record_count
            ),
            "held_unfinalized_class_sessions": held_unfinalized_sessions,
            "past_scheduled_class_sessions": scheduled_past_sessions,
            "assessments": assessment_count,
            "assessment_rosters": roster_count,
            "finalized_assessment_rosters": finalized_roster_count,
            "finalized_assessment_participants": (
                finalized_assessment_participant_count
            ),
            "assessments_without_rosters": assessments_without_roster,
            "pending_entries_in_open_rosters": pending_roster_entries,
            "published_course_grades": published_grade_count,
            "draft_course_grades": draft_grade_count,
        },
        "dropout_ml": {
            "status": "DEFERRED",
            "reason": (
                "This coverage summary does not establish a sufficient "
                "sample size or predictive validity. Verified multi-term "
                "student outcomes and time-separated validation are still "
                "required."
            ),
            "outcome_contract": get_dropout_outcome_contract(),
            "training_ready": False,
            "blocking_requirements": [
                "VERIFIED_MULTI_TERM_LIFECYCLE_OUTCOMES",
                "COMPLETE_NEXT_TERM_OBSERVATION_WINDOWS",
                "INSTITUTIONALLY_VERIFIED_ACADEMIC_CALENDAR",
                "TIME_SEPARATED_TRAINING_VALIDATION_SPLITS",
                "CALIBRATION_AND_FAIRNESS_EVALUATION",
            ],
        },
        "methodology": [
            "This is a read-only, institution-wide data coverage summary; it does not change academic-year or semester dates/statuses.",
            "Calendar findings identify status/date combinations that need administrator review; they do not infer which value is correct.",
            "Counts describe recorded rows only. Zero coverage is unavailable evidence, not proof that no event occurred.",
            "Student lifecycle tracking is forward-only. Existing profiles without status events are not historically backfilled.",
            "Assignment denominators require an enrollment status event effective by each deadline; legacy enrollment/deadline pairs without such an event remain unknown.",
            "Published grades, finalized attendance registers, and finalized assessment rosters are counted separately from drafts or incomplete records.",
            "The report is not a dropout-risk score and does not determine ML readiness from a sample-size threshold.",
        ],
    }
