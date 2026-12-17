
from app.extensions import db
from app.models.base import BaseModel, UUIDMixin


class Classroom(UUIDMixin, BaseModel):

    __tablename__ = "classrooms"

    __table_args__ = (
        db.CheckConstraint(
            "capacity > 0",
            name="ck_classroom_capacity",
        ),
        db.CheckConstraint(
            "status IN ('ACTIVE', 'INACTIVE')",
            name="ck_classroom_status",
        ),
        db.UniqueConstraint(
            "building",
            "room_number",
            name="uq_classroom_building_room",
        ),
    )

    building = db.Column(
        db.String(100),
        nullable=False,
    )

    room_number = db.Column(
        db.String(30),
        nullable=False,
    )

    capacity = db.Column(
        db.Integer,
        nullable=False,
    )

    room_type = db.Column(
        db.String(30),
        nullable=False,
        default="CLASSROOM",
        server_default="CLASSROOM",
    )

    status = db.Column(
        db.String(20),
        nullable=False,
        default="ACTIVE",
        server_default="ACTIVE",
    )

    timetable_slots = db.relationship(
        "TimetableSlot",
        back_populates="classroom",
        lazy="selectin",
    )

    def __repr__(self):
        return (
            f"<Classroom {self.building} "
            f"{self.room_number}>"
        )


class TimetableSlot(UUIDMixin, BaseModel):

    __tablename__ = "timetable_slots"

    __table_args__ = (
        db.CheckConstraint(
            "day_of_week BETWEEN 1 AND 7",
            name="ck_timetable_day_of_week",
        ),
        db.CheckConstraint(
            "start_time < end_time",
            name="ck_timetable_time_range",
        ),
        db.CheckConstraint(
            "status IN ('ACTIVE', 'CANCELLED')",
            name="ck_timetable_status",
        ),
        db.Index(
            "ix_timetable_faculty_day",
            "faculty_id",
            "day_of_week",
        ),
        db.Index(
            "ix_timetable_classroom_day",
            "classroom_id",
            "day_of_week",
        ),
        db.Index(
            "ix_timetable_offering_day",
            "offering_id",
            "day_of_week",
        ),
    )

    offering_id = db.Column(
        db.UUID(as_uuid=True),
        db.ForeignKey("course_offerings.id"),
        nullable=False,
        index=True,
    )

    faculty_id = db.Column(
        db.UUID(as_uuid=True),
        db.ForeignKey("faculties.id"),
        nullable=False,
        index=True,
    )

    classroom_id = db.Column(
        db.UUID(as_uuid=True),
        db.ForeignKey("classrooms.id"),
        nullable=False,
        index=True,
    )

    day_of_week = db.Column(
        db.Integer,
        nullable=False,
    )

    start_time = db.Column(
        db.Time,
        nullable=False,
    )

    end_time = db.Column(
        db.Time,
        nullable=False,
    )

    effective_from = db.Column(
        db.Date,
        nullable=False,
    )

    effective_until = db.Column(
        db.Date,
        nullable=False,
    )

    session_type = db.Column(
        db.String(30),
        nullable=False,
        default="LECTURE",
        server_default="LECTURE",
    )

    status = db.Column(
        db.String(20),
        nullable=False,
        default="ACTIVE",
        server_default="ACTIVE",
    )

    remarks = db.Column(
        db.String(255),
        nullable=True,
    )

    offering = db.relationship(
        "CourseOffering",
        lazy="selectin",
    )

    faculty = db.relationship(
        "Faculty",
        lazy="selectin",
    )

    classroom = db.relationship(
        "Classroom",
        back_populates="timetable_slots",
        lazy="selectin",
    )

    class_sessions = db.relationship(
        "ClassSession",
        back_populates="timetable_slot",
        lazy="selectin",
    )

    def __repr__(self):
        return (
            f"<TimetableSlot {self.offering_id} "
            f"day={self.day_of_week}>"
        )


class ClassSession(UUIDMixin, BaseModel):
    __tablename__ = "class_sessions"

    __table_args__ = (
        db.Index(
            "ix_class_session_offering_status_finalized",
            "offering_id",
            "status",
            "attendance_finalized",
        ),
        db.CheckConstraint(
            "start_time < end_time",
            name="ck_class_session_time_range",
        ),
        db.CheckConstraint(
            "status IN ('SCHEDULED', 'HELD', 'CANCELLED')",
            name="ck_class_session_status",
        ),
        db.CheckConstraint(
            "(status = 'HELD' AND held_at IS NOT NULL) OR "
            "(status != 'HELD' AND held_at IS NULL)",
            name="ck_class_session_held_state",
        ),
        db.CheckConstraint(
            "(attendance_finalized = TRUE AND finalized_at IS NOT NULL) OR "
            "(attendance_finalized = FALSE AND finalized_at IS NULL)",
            name="ck_class_session_finalized_state",
        ),
        db.UniqueConstraint(
            "timetable_slot_id",
            "session_date",
            name="uq_class_session_slot_date",
        ),
        db.Index(
            "ix_class_session_offering_date_status",
            "offering_id",
            "session_date",
            "status",
        ),
    )

    timetable_slot_id = db.Column(
        db.UUID(as_uuid=True),
        db.ForeignKey("timetable_slots.id", ondelete="RESTRICT"),
        nullable=False,
    )
    offering_id = db.Column(
        db.UUID(as_uuid=True),
        db.ForeignKey("course_offerings.id", ondelete="RESTRICT"),
        nullable=False,
    )
    session_date = db.Column(db.Date, nullable=False)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    session_type = db.Column(
        db.String(30),
        nullable=False,
        default="LECTURE",
        server_default="LECTURE",
    )
    status = db.Column(
        db.String(20),
        nullable=False,
        default="SCHEDULED",
        server_default="SCHEDULED",
    )
    attendance_finalized = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
        server_default=db.false(),
    )
    created_by = db.Column(
        db.UUID(as_uuid=True),
        db.ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    held_at = db.Column(db.DateTime(timezone=True), nullable=True)
    finalized_at = db.Column(db.DateTime(timezone=True), nullable=True)

    timetable_slot = db.relationship(
        "TimetableSlot",
        back_populates="class_sessions",
        lazy="selectin",
    )
    offering = db.relationship("CourseOffering", lazy="selectin")
    creator = db.relationship("User", lazy="selectin")
    enrollment_snapshots = db.relationship(
        "ClassSessionEnrollment",
        back_populates="class_session",
        lazy="selectin",
        cascade="all, delete-orphan",
    )
    attendance_records = db.relationship(
        "Attendance",
        back_populates="class_session",
        lazy="selectin",
    )


class ClassSessionEnrollment(UUIDMixin, BaseModel):
    __tablename__ = "class_session_enrollments"

    __table_args__ = (
        db.UniqueConstraint(
            "class_session_id",
            "enrollment_id",
            name="uq_class_session_enrollment",
        ),
        db.Index(
            "ix_class_session_enrollment_enrollment",
            "enrollment_id",
        ),
    )

    class_session_id = db.Column(
        db.UUID(as_uuid=True),
        db.ForeignKey("class_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    enrollment_id = db.Column(
        db.UUID(as_uuid=True),
        db.ForeignKey("enrollments.id", ondelete="RESTRICT"),
        nullable=False,
    )

    class_session = db.relationship(
        "ClassSession",
        back_populates="enrollment_snapshots",
        lazy="selectin",
    )
    enrollment = db.relationship("Enrollment", lazy="selectin")
