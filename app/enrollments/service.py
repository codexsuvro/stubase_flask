from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from app.extensions import db
from app.models.student import Student
from app.models.enrollment import Enrollment
from app.models.enrollment_status_history import EnrollmentStatusHistory
from app.models.course_offering import CourseOffering
from app.student_lifecycle.service import (
    is_student_eligible_for_enrollment,
)
from app.enrollments.repository import (
    create_enrollment as save_enrollment,
    get_enrollment_by_unique_fields,
)
from app.course_prerequisites.service import (
    validate_student_prerequisites,
    InvalidCoursePrerequisiteError,
)


class StudentNotFoundError(Exception):
    pass


class OfferingNotFoundError(Exception):
    pass


class InvalidEnrollmentError(Exception):
    pass


class DuplicateEnrollmentError(Exception):
    pass


class EnrollmentNotFoundError(Exception):
    pass


ENROLLMENT_STATUS_TRANSITIONS = {
    "ENROLLED": {"WITHDRAWN", "COMPLETED"},
    "WITHDRAWN": {"ENROLLED"},
    "COMPLETED": set(),
}


def create_enrollment(data, actor_user_id):

    student = db.session.get(
        Student,
        data["student_id"],
    )

    if student is None:
        raise StudentNotFoundError(
            "Student not found."
        )
    if not is_student_eligible_for_enrollment(student):
        raise InvalidEnrollmentError(
            "Only students with ACTIVE institutional status can enroll."
        )

    # Lock the offering row before validating capacity.
    offering = db.session.scalar(
        select(CourseOffering)
        .where(CourseOffering.id == data["offering_id"])
        .with_for_update()
    )
    if offering is None:
        raise OfferingNotFoundError(
            "Course offering not found."
        )

    if offering.status != "OPEN":
        raise InvalidEnrollmentError(
            "Students can enroll only in OPEN course offerings."
        )

    semester = offering.semester
    academic_year = semester.academic_year

    if semester.status != "ACTIVE":
        raise InvalidEnrollmentError(
            "Enrollment requires an ACTIVE semester."
        )

    if academic_year.status != "ACTIVE":
        raise InvalidEnrollmentError(
            "Enrollment requires an ACTIVE academic year."
        )

    if student.department_id != offering.course.department_id:
        raise InvalidEnrollmentError(
            "Student and course must belong to the same department."
        )

    existing = get_enrollment_by_unique_fields(
        student.id,
        offering.id,
    )

    if existing is not None:
        raise DuplicateEnrollmentError(
            "Student is already enrolled in this course offering."
        )

    # Validate all configured course prerequisites.
    try:
        validate_student_prerequisites(
            student.id,
            offering.course_id,
        )

    except InvalidCoursePrerequisiteError as exc:
        raise InvalidEnrollmentError(str(exc)) from exc

    enrollment_count = db.session.scalar(
        select(func.count(Enrollment.id)).where(
            Enrollment.offering_id == offering.id,
            Enrollment.status == "ENROLLED",
        )
    ) or 0

    if enrollment_count >= offering.capacity:
        raise InvalidEnrollmentError(
            "Course offering has reached its enrollment capacity. "
            "Student may join the waitlist."
        )

    effective_at = datetime.now(UTC)
    enrollment = Enrollment(
        student_id=student.id,
        course_id=offering.course_id,
        offering_id=offering.id,
        academic_year=academic_year.name,
        semester=semester.semester_number,
        status="ENROLLED",
        created_at=effective_at,
        updated_at=effective_at,
    )
    status_history = EnrollmentStatusHistory(
        enrollment=enrollment,
        previous_status=None,
        new_status="ENROLLED",
        effective_at=effective_at,
        changed_by_user_id=actor_user_id,
        reason="Enrollment created by an administrator.",
    )

    try:
        return save_enrollment(enrollment, status_history)
    except IntegrityError as exc:
        db.session.rollback()

        existing = get_enrollment_by_unique_fields(
            student.id,
            offering.id,
        )

        if existing is not None:
            raise DuplicateEnrollmentError(
                "Student is already enrolled in this course offering."
            ) from exc
        raise
    except Exception:
        db.session.rollback()
        raise


def _get_enrollment_for_status_update(enrollment_id):
    enrollment = db.session.get(Enrollment, enrollment_id)
    if enrollment is None:
        raise EnrollmentNotFoundError("Enrollment not found.")

    if enrollment.offering_id is not None:
        offering = db.session.scalar(
            select(CourseOffering)
            .where(CourseOffering.id == enrollment.offering_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if offering is None:
            raise InvalidEnrollmentError(
                "The enrollment's course offering could not be found."
            )

    enrollment = db.session.scalar(
        select(Enrollment)
        .where(Enrollment.id == enrollment_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if enrollment is None:
        raise EnrollmentNotFoundError("Enrollment not found.")
    return enrollment


def _validate_enrollment_reactivation(enrollment):
    offering = enrollment.offering
    if offering is None:
        raise InvalidEnrollmentError(
            "A legacy enrollment without an offering cannot be reactivated."
        )
    if offering.status != "OPEN":
        raise InvalidEnrollmentError(
            "A withdrawn enrollment can be reactivated only in an OPEN offering."
        )
    if offering.semester.status != "ACTIVE":
        raise InvalidEnrollmentError(
            "A withdrawn enrollment can be reactivated only in an ACTIVE semester."
        )
    if offering.semester.academic_year.status != "ACTIVE":
        raise InvalidEnrollmentError(
            "A withdrawn enrollment can be reactivated only in an ACTIVE academic year."
        )

    enrolled_count = db.session.scalar(
        select(func.count(Enrollment.id)).where(
            Enrollment.offering_id == offering.id,
            Enrollment.status == "ENROLLED",
        )
    ) or 0
    if enrolled_count >= offering.capacity:
        raise InvalidEnrollmentError(
            "Course offering has reached its enrollment capacity."
        )


def get_enrollment_status_history(enrollment_id):
    enrollment = db.session.get(Enrollment, enrollment_id)
    if enrollment is None:
        raise EnrollmentNotFoundError("Enrollment not found.")

    events = db.session.scalars(
        select(EnrollmentStatusHistory)
        .where(EnrollmentStatusHistory.enrollment_id == enrollment.id)
        .order_by(
            EnrollmentStatusHistory.effective_at,
            EnrollmentStatusHistory.created_at,
            EnrollmentStatusHistory.id,
        )
    ).all()
    return {
        "enrollment_id": enrollment.id,
        "current_status": enrollment.status,
        "history_complete": bool(
            events and events[0].previous_status is None
        ),
        "events": [
            {
                "id": event.id,
                "previous_status": event.previous_status,
                "new_status": event.new_status,
                "effective_at": event.effective_at,
                "changed_by_user_id": event.changed_by_user_id,
                "reason": event.reason,
                "recorded_at": event.created_at,
            }
            for event in events
        ],
    }


def update_enrollment_status(
    enrollment_id,
    new_status,
    reason,
    actor_user_id,
):
    if new_status not in ENROLLMENT_STATUS_TRANSITIONS:
        raise InvalidEnrollmentError("Unsupported enrollment status.")

    reason = reason.strip()
    if not reason:
        raise InvalidEnrollmentError(
            "A reason is required for every enrollment status change."
        )

    enrollment = _get_enrollment_for_status_update(enrollment_id)
    allowed_statuses = ENROLLMENT_STATUS_TRANSITIONS[enrollment.status]
    if new_status not in allowed_statuses:
        raise InvalidEnrollmentError(
            f"Enrollment status cannot change from {enrollment.status} "
            f"to {new_status}."
        )

    if enrollment.status == "WITHDRAWN" and new_status == "ENROLLED":
        _validate_enrollment_reactivation(enrollment)

    effective_at = datetime.now(UTC)
    status_history = EnrollmentStatusHistory(
        enrollment_id=enrollment.id,
        previous_status=enrollment.status,
        new_status=new_status,
        effective_at=effective_at,
        changed_by_user_id=actor_user_id,
        reason=reason,
    )
    enrollment.status = new_status
    db.session.add(status_history)

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise

    return get_enrollment_status_history(enrollment.id)