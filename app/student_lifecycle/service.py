from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models.student import Student
from app.models.student_lifecycle_event import StudentLifecycleEvent
from app.student_lifecycle.constants import (
    STUDENT_STATUSES,
    STUDENT_STATUS_TRANSITIONS,
)


class StudentLifecycleNotFoundError(Exception):
    pass


class InvalidStudentStatusTransitionError(Exception):
    pass


def is_student_eligible_for_enrollment(student):
    return (
        student is not None
        and student.institutional_status in (None, "ACTIVE")
    )


def _get_student_or_raise(student_id):
    student = db.session.get(Student, student_id)
    if student is None:
        raise StudentLifecycleNotFoundError("Student not found.")
    return student


def _get_events(student_id):
    return db.session.scalars(
        select(StudentLifecycleEvent)
        .where(StudentLifecycleEvent.student_id == student_id)
        .order_by(
            StudentLifecycleEvent.effective_at,
            StudentLifecycleEvent.created_at,
            StudentLifecycleEvent.id,
        )
    ).all()


def get_student_lifecycle(student_id):
    student = _get_student_or_raise(student_id)
    events = _get_events(student.id)
    first_event = events[0] if events else None
    tracking_started_at = (
        first_event.effective_at if first_event is not None else None
    )
    history_from_admission_complete = bool(
        first_event is not None
        and first_event.previous_status is None
        and first_event.new_status == "ACTIVE"
        and first_event.effective_at.date() == student.admission_date
    )

    return {
        "student_id": student.id,
        "admission_date": student.admission_date,
        "current_status": student.institutional_status,
        "history_from_admission_complete": history_from_admission_complete,
        "tracking_started_at": tracking_started_at,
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


def update_student_status(
    student_id,
    new_status,
    reason,
    actor_user_id,
    effective_at=None,
):
    if new_status not in STUDENT_STATUSES:
        raise InvalidStudentStatusTransitionError(
            "Unsupported institutional student status."
        )

    reason = reason.strip()
    if not reason:
        raise InvalidStudentStatusTransitionError(
            "A reason is required for every student status event."
        )

    now = datetime.now(UTC)
    effective_at = effective_at or now
    if effective_at.tzinfo is None or effective_at.utcoffset() is None:
        raise InvalidStudentStatusTransitionError(
            "A timezone-aware effective timestamp is required."
        )
    effective_at = effective_at.astimezone(UTC)
    if effective_at > now:
        raise InvalidStudentStatusTransitionError(
            "A student status cannot take effect in the future."
        )

    student = db.session.scalar(
        select(Student)
        .where(Student.id == student_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if student is None:
        raise StudentLifecycleNotFoundError("Student not found.")

    previous_status = student.institutional_status
    if previous_status is not None:
        allowed_statuses = STUDENT_STATUS_TRANSITIONS[previous_status]
        if new_status not in allowed_statuses:
            raise InvalidStudentStatusTransitionError(
                f"Student status cannot change from {previous_status} "
                f"to {new_status}."
            )

    latest_event = db.session.scalar(
        select(StudentLifecycleEvent)
        .where(StudentLifecycleEvent.student_id == student.id)
        .order_by(
            StudentLifecycleEvent.effective_at.desc(),
            StudentLifecycleEvent.created_at.desc(),
            StudentLifecycleEvent.id.desc(),
        )
        .limit(1)
    )
    if latest_event is not None:
        if latest_event.new_status != previous_status:
            raise InvalidStudentStatusTransitionError(
                "Student status and lifecycle history are inconsistent."
            )
        if effective_at < latest_event.effective_at:
            raise InvalidStudentStatusTransitionError(
                "Effective time cannot precede the latest recorded status event."
            )

    event = StudentLifecycleEvent(
        student_id=student.id,
        previous_status=previous_status,
        new_status=new_status,
        effective_at=effective_at,
        changed_by_user_id=actor_user_id,
        reason=reason,
    )
    student.institutional_status = new_status
    db.session.add(event)

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise
    except Exception:
        db.session.rollback()
        raise

    return get_student_lifecycle(student.id)
