from datetime import date
from app.extensions import db
from app.models.base import BaseModel, UUIDMixin


class Attendance(UUIDMixin, BaseModel):

    __tablename__ = "attendances"

    __table_args__ = (
        db.Index(
            "uq_attendance_enrollment_legacy_date",
            "enrollment_id",
            "attendance_date",
            unique=True,
            postgresql_where=db.text("class_session_id IS NULL"),
            sqlite_where=db.text("class_session_id IS NULL"),
        ),
        db.Index(
            "uq_attendance_enrollment_class_session",
            "enrollment_id",
            "class_session_id",
            unique=True,
            postgresql_where=db.text("class_session_id IS NOT NULL"),
            sqlite_where=db.text("class_session_id IS NOT NULL"),
        ),
    )

    class_session_id = db.Column(
        db.UUID(as_uuid=True),
        db.ForeignKey("class_sessions.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )

    enrollment_id = db.Column(
        db.UUID(as_uuid=True),
        db.ForeignKey("enrollments.id"),
        nullable=False,
    )

    attendance_date = db.Column(
        db.Date,
        default=date.today,
        nullable=False,
    )

    status = db.Column(
        db.String(20),
        nullable=False,
    )

    remarks = db.Column(
        db.String(255),
        nullable=True,
    )
    
    enrollment = db.relationship(
        "Enrollment",
        back_populates="attendances",
        lazy="selectin",
    )

    class_session = db.relationship(
        "ClassSession",
        back_populates="attendance_records",
        lazy="selectin",
    )

    def __repr__(self):
        return (
            f"<Attendance {self.enrollment_id} "
            f"{self.attendance_date}>"
        )