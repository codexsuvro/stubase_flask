from app.extensions import db
from app.models.base import BaseModel, UUIDMixin


class StudentLifecycleEvent(UUIDMixin, BaseModel):
    __tablename__ = "student_lifecycle_events"

    __table_args__ = (
        db.CheckConstraint(
            "previous_status IS NULL OR previous_status IN "
            "('ACTIVE', 'LEAVE_OF_ABSENCE', 'WITHDRAWN', "
            "'DISMISSED', 'GRADUATED', 'TRANSFERRED')",
            name="ck_student_lifecycle_previous_status",
        ),
        db.CheckConstraint(
            "new_status IN "
            "('ACTIVE', 'LEAVE_OF_ABSENCE', 'WITHDRAWN', "
            "'DISMISSED', 'GRADUATED', 'TRANSFERRED')",
            name="ck_student_lifecycle_new_status",
        ),
        db.CheckConstraint(
            "previous_status IS NULL OR previous_status != new_status",
            name="ck_student_lifecycle_transition",
        ),
        db.Index(
            "ix_student_lifecycle_student_effective",
            "student_id",
            "effective_at",
        ),
        db.Index(
            "ix_student_lifecycle_actor",
            "changed_by_user_id",
        ),
    )

    student_id = db.Column(
        db.UUID(as_uuid=True),
        db.ForeignKey("students.id", ondelete="RESTRICT"),
        nullable=False,
    )

    previous_status = db.Column(
        db.String(30),
        nullable=True,
    )

    new_status = db.Column(
        db.String(30),
        nullable=False,
    )

    effective_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
    )

    changed_by_user_id = db.Column(
        db.UUID(as_uuid=True),
        db.ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    reason = db.Column(
        db.String(500),
        nullable=False,
    )

    student = db.relationship(
        "Student",
        back_populates="lifecycle_events",
        lazy="selectin",
    )

    changed_by = db.relationship(
        "User",
        lazy="selectin",
    )
