from flask.views import MethodView
from flask_jwt_extended import get_jwt_identity
from flask_smorest import Blueprint, abort

from app.auth.permissions import role_required
from app.student_lifecycle.schemas import (
    StudentLifecycleResponseSchema,
    StudentStatusUpdateSchema,
)
from app.student_lifecycle.service import (
    InvalidStudentStatusTransitionError,
    StudentLifecycleNotFoundError,
    get_student_lifecycle,
    update_student_status,
)


blp = Blueprint(
    "StudentLifecycle",
    __name__,
    url_prefix="/students",
    description="Institutional student status and outcome history.",
)


@blp.route("/<uuid:student_id>/lifecycle")
class StudentLifecycleResource(MethodView):
    @blp.doc(
        summary="Get institutional student lifecycle",
        description=(
            "ADMIN only. Returns official student status events. Existing "
            "profiles are not backfilled; tracking begins when the first "
            "status event is recorded. Course enrollment status is separate."
        ),
        security=[{"bearerAuth": []}],
    )
    @blp.response(200, StudentLifecycleResponseSchema)
    @role_required("ADMIN")
    def get(self, student_id):
        try:
            return get_student_lifecycle(student_id)
        except StudentLifecycleNotFoundError as exc:
            abort(404, message=str(exc))


@blp.route("/<uuid:student_id>/status")
class StudentLifecycleStatusResource(MethodView):
    @blp.doc(
        summary="Record an institutional student status",
        description=(
            "ADMIN only. Records a reasoned status change with an effective "
            "timestamp. This does not change course-level enrollments."
        ),
        security=[{"bearerAuth": []}],
    )
    @blp.arguments(StudentStatusUpdateSchema)
    @blp.response(200, StudentLifecycleResponseSchema)
    @role_required("ADMIN")
    def patch(self, data, student_id):
        try:
            return update_student_status(
                student_id=student_id,
                new_status=data["status"],
                reason=data["reason"],
                actor_user_id=get_jwt_identity(),
                effective_at=data.get("effective_at"),
            )
        except StudentLifecycleNotFoundError as exc:
            abort(404, message=str(exc))
        except InvalidStudentStatusTransitionError as exc:
            abort(409, message=str(exc))
