from app.extensions import db
from app.models.base import BaseModel, UUIDMixin


class AssessmentParticipationRoster(UUIDMixin, BaseModel):
    __tablename__ = "assessment_participation_rosters"

    __table_args__ = (
        db.Index(
            "ix_assessment_roster_assessment_finalized",
            "assessment_id",
            "finalized_at",
        ),
        db.UniqueConstraint(
            "assessment_id",
            name="uq_assessment_participation_roster_assessment",
        ),
        db.CheckConstraint(
            "(finalized_at IS NULL AND finalized_by IS NULL) OR "
            "(finalized_at IS NOT NULL AND finalized_by IS NOT NULL)",
            name="ck_assessment_roster_finalized_state",
        ),
    )

    assessment_id = db.Column(
        db.UUID(as_uuid=True),
        db.ForeignKey("assessments.id", ondelete="RESTRICT"),
        nullable=False,
    )

    captured_by = db.Column(
        db.UUID(as_uuid=True),
        db.ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    finalized_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True,
    )

    finalized_by = db.Column(
        db.UUID(as_uuid=True),
        db.ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )

    assessment = db.relationship(
        "Assessment",
        back_populates="participation_roster",
        lazy="selectin",
    )

    entries = db.relationship(
        "AssessmentParticipation",
        back_populates="roster",
        lazy="selectin",
        cascade="all, delete-orphan",
        order_by="AssessmentParticipation.created_at",
    )

    capturer = db.relationship(
        "User",
        foreign_keys=[captured_by],
        lazy="selectin",
    )

    finalizer = db.relationship(
        "User",
        foreign_keys=[finalized_by],
        lazy="selectin",
    )


class AssessmentParticipation(UUIDMixin, BaseModel):
    __tablename__ = "assessment_participations"

    __table_args__ = (
        db.UniqueConstraint(
            "roster_id",
            "enrollment_id",
            name="uq_assessment_participation_roster_enrollment",
        ),
        db.CheckConstraint(
            "status IN ('PENDING', 'ATTENDED', 'ABSENT', 'EXCUSED')",
            name="ck_assessment_participation_status",
        ),
        db.CheckConstraint(
            "(status = 'PENDING' AND marked_by IS NULL) OR "
            "(status != 'PENDING' AND marked_by IS NOT NULL)",
            name="ck_assessment_participation_marker",
        ),
    )

    roster_id = db.Column(
        db.UUID(as_uuid=True),
        db.ForeignKey(
            "assessment_participation_rosters.id",
            ondelete="CASCADE",
        ),
        nullable=False,
    )

    enrollment_id = db.Column(
        db.UUID(as_uuid=True),
        db.ForeignKey("enrollments.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    status = db.Column(
        db.String(20),
        nullable=False,
        default="PENDING",
        server_default="PENDING",
    )

    marked_by = db.Column(
        db.UUID(as_uuid=True),
        db.ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )

    roster = db.relationship(
        "AssessmentParticipationRoster",
        back_populates="entries",
        lazy="selectin",
    )

    enrollment = db.relationship(
        "Enrollment",
        back_populates="assessment_participations",
        lazy="selectin",
    )

    marker = db.relationship(
        "User",
        foreign_keys=[marked_by],
        lazy="selectin",
    )

    audit_events = db.relationship(
        "AssessmentParticipationAudit",
        back_populates="participation",
        lazy="selectin",
        cascade="all, delete-orphan",
        order_by="AssessmentParticipationAudit.created_at",
    )


class AssessmentParticipationAudit(UUIDMixin, BaseModel):
    __tablename__ = "assessment_participation_audits"
    __table_args__ = (
        db.Index(
            "ix_assessment_participation_audits_participation",
            "participation_id",
        ),
        db.Index(
            "ix_assessment_participation_audits_actor",
            "changed_by_user_id",
        ),
    )

    participation_id = db.Column(
        db.UUID(as_uuid=True),
        db.ForeignKey("assessment_participations.id", ondelete="CASCADE"),
        nullable=False,
    )

    changed_by_user_id = db.Column(
        db.UUID(as_uuid=True),
        db.ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    previous_status = db.Column(
        db.String(20),
        nullable=False,
    )

    new_status = db.Column(
        db.String(20),
        nullable=False,
    )

    participation = db.relationship(
        "AssessmentParticipation",
        back_populates="audit_events",
        lazy="selectin",
    )

    changed_by = db.relationship(
        "User",
        lazy="selectin",
    )
