from app.extensions import db
from app.models.base import BaseModel, UUIDMixin


class EnrollmentStatusHistory(UUIDMixin, BaseModel):
    __tablename__ = "enrollment_status_history"

    __table_args__ = (
        db.CheckConstraint(
            "previous_status IS NULL OR "
            "previous_status IN ('ENROLLED', 'WITHDRAWN', 'COMPLETED')",
            name="ck_enrollment_history_previous_status",
        ),
        db.CheckConstraint(
            "new_status IN ('ENROLLED', 'WITHDRAWN', 'COMPLETED')",
            name="ck_enrollment_history_new_status",
        ),
        db.CheckConstraint(
            "(previous_status IS NULL AND new_status = 'ENROLLED') OR "
            "(previous_status IS NOT NULL AND previous_status != new_status)",
            name="ck_enrollment_history_transition",
        ),
        db.Index(
            "ix_enrollment_status_history_enrollment_effective",
            "enrollment_id",
            "effective_at",
        ),
        db.Index(
            "ix_enrollment_status_history_actor",
            "changed_by_user_id",
        ),
    )

    enrollment_id = db.Column(
        db.UUID(as_uuid=True),
        db.ForeignKey("enrollments.id", ondelete="RESTRICT"),
        nullable=False,
    )

    previous_status = db.Column(
        db.String(20),
        nullable=True,
    )

    new_status = db.Column(
        db.String(20),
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

    enrollment = db.relationship(
        "Enrollment",
        back_populates="status_history",
        lazy="selectin",
    )

    changed_by = db.relationship(
        "User",
        lazy="selectin",
    )
