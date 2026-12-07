from marshmallow import (
    Schema,
    ValidationError,
    fields,
    validate,
    validates_schema,
)

from app.student_lifecycle.constants import STUDENT_STATUSES


class StudentStatusUpdateSchema(Schema):
    status = fields.String(
        required=True,
        validate=validate.OneOf(STUDENT_STATUSES),
    )
    reason = fields.String(
        required=True,
        validate=validate.Length(min=3, max=500),
    )
    effective_at = fields.DateTime(
        required=False,
        allow_none=True,
    )

    @validates_schema
    def validate_effective_at_timezone(self, data, **_kwargs):
        del _kwargs
        effective_at = data.get("effective_at")
        if (
            effective_at is not None
            and (
                effective_at.tzinfo is None
                or effective_at.utcoffset() is None
            )
        ):
            raise ValidationError({
                "effective_at": [
                    "A timezone-aware timestamp is required."
                ]
            })


class StudentLifecycleEventSchema(Schema):
    id = fields.UUID()
    previous_status = fields.String(allow_none=True)
    new_status = fields.String()
    effective_at = fields.DateTime()
    changed_by_user_id = fields.UUID()
    reason = fields.String()
    recorded_at = fields.DateTime()


class StudentLifecycleResponseSchema(Schema):
    student_id = fields.UUID()
    admission_date = fields.Date()
    current_status = fields.String(allow_none=True)
    history_from_admission_complete = fields.Boolean()
    tracking_started_at = fields.DateTime(allow_none=True)
    events = fields.List(
        fields.Nested(StudentLifecycleEventSchema)
    )
