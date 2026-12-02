from flask.views import MethodView
from flask_smorest import Blueprint, abort
from flask_jwt_extended import get_jwt_identity
from werkzeug.exceptions import Forbidden, NotFound

from app.auth.permissions import role_required
from app.timetable.schemas import (
    ClassroomCreateSchema,
    ClassroomUpdateSchema,
    ClassroomResponseSchema,
    TimetableSlotCreateSchema,
    TimetableSlotUpdateSchema,
    TimetableSlotFilterSchema,
    TimetableSlotResponseSchema,
    ClassSessionCreateSchema,
    ClassSessionQuerySchema,
    ClassSessionResponseSchema,
)
from app.timetable.service import (
    create_classroom,
    get_classroom,
    get_all_classrooms,
    update_classroom,
    create_timetable_slot,
    get_timetable_slot,
    get_all_timetable_slots,
    update_timetable_slot,
    cancel_timetable_slot,
    TimetableValidationError,
    TimetableConflictError,
    create_class_session,
    get_class_sessions,
    mark_class_session_held,
    finalize_class_session_attendance,
    cancel_class_session,
)


blp = Blueprint(
    "Timetable",
    __name__,
    url_prefix="/",
    description="Classroom and timetable management.",
)


@blp.route("/classrooms")
class ClassroomCollectionResource(MethodView):

    @blp.doc(
        summary="Create a classroom",
        description="ADMIN only. Registers a classroom or laboratory.",
        security=[{"bearerAuth": []}],
    )
    @blp.arguments(ClassroomCreateSchema)
    @blp.response(201, ClassroomResponseSchema)
    @role_required("ADMIN")
    def post(self, data):
        try:
            return create_classroom(data)
        except TimetableConflictError as exc:
            abort(409, message=str(exc))
        except TimetableValidationError as exc:
            abort(422, message=str(exc))

    @blp.doc(
        summary="List classrooms",
        description="ADMIN only. Supports filtering by classroom status.",
        security=[{"bearerAuth": []}],
    )
    @blp.response(200, ClassroomResponseSchema(many=True))
    @role_required("ADMIN")
    def get(self):
        from flask import request

        status = request.args.get("status")

        if status and status not in {"ACTIVE", "INACTIVE"}:
            abort(422, message="Invalid classroom status.")

        return get_all_classrooms(status=status)


@blp.route("/classrooms/<uuid:classroom_id>")
class ClassroomDetailResource(MethodView):

    @blp.doc(
        summary="Get classroom details",
        security=[{"bearerAuth": []}],
    )
    @blp.response(200, ClassroomResponseSchema)
    @role_required("ADMIN")
    def get(self, classroom_id):
        try:
            return get_classroom(classroom_id)
        except Exception as exc:
            if exc.__class__.__name__ == "NotFound":
                abort(404, message=str(exc))
            raise

    @blp.doc(
        summary="Update classroom",
        description="ADMIN only.",
        security=[{"bearerAuth": []}],
    )
    @blp.arguments(ClassroomUpdateSchema)
    @blp.response(200, ClassroomResponseSchema)
    @role_required("ADMIN")
    def patch(self, data, classroom_id):
        try:
            return update_classroom(classroom_id, data)
        except TimetableConflictError as exc:
            abort(409, message=str(exc))
        except TimetableValidationError as exc:
            abort(422, message=str(exc))
        except Exception as exc:
            if exc.__class__.__name__ == "NotFound":
                abort(404, message=str(exc))
            raise


@blp.route("/timetable/slots")
class TimetableSlotCollectionResource(MethodView):

    @blp.doc(
        summary="Create a timetable slot",
        description=(
            "ADMIN only. Creates a weekly recurring timetable slot. "
            "Faculty is inherited from the selected Course Offering."
        ),
        security=[{"bearerAuth": []}],
    )
    @blp.arguments(TimetableSlotCreateSchema)
    @blp.response(201, TimetableSlotResponseSchema)
    @role_required("ADMIN")
    def post(self, data):
        try:
            return create_timetable_slot(
                data,
                user_id=get_jwt_identity(),
            )
        except TimetableConflictError as exc:
            abort(409, message=str(exc))
        except TimetableValidationError as exc:
            abort(422, message=str(exc))
        except Exception as exc:
            if exc.__class__.__name__ == "NotFound":
                abort(404, message=str(exc))
            raise

    @blp.doc(
        summary="List timetable slots",
        description=(
            "ADMIN can filter all slots. FACULTY can view only "
            "their own assigned timetable."
        ),
        security=[{"bearerAuth": []}],
    )
    @blp.arguments(
        TimetableSlotFilterSchema,
        location="query",
    )
    @blp.response(200, TimetableSlotResponseSchema(many=True))
    @role_required("ADMIN", "FACULTY")
    def get(self, query_args):
        user_id = get_jwt_identity()

        from app.auth.repository import get_user_by_id
        user = get_user_by_id(user_id)
        role_name = user.role.role_name.upper()

        if role_name == "FACULTY":
            query_args.pop("faculty_id", None)

        return get_all_timetable_slots(
            query_args,
            user_id=user_id if role_name == "FACULTY" else None,
        )


@blp.route("/timetable/slots/<uuid:slot_id>")
class TimetableSlotDetailResource(MethodView):

    @blp.doc(
        summary="Get timetable slot",
        description=(
            "ADMIN can view any slot. FACULTY can view only "
            "their own assigned slot."
        ),
        security=[{"bearerAuth": []}],
    )
    @blp.response(200, TimetableSlotResponseSchema)
    @role_required("ADMIN", "FACULTY")
    def get(self, slot_id):
        from app.auth.repository import get_user_by_id

        user = get_user_by_id(get_jwt_identity())
        role_name = user.role.role_name.upper()

        try:
            return get_timetable_slot(
                slot_id,
                user_id=(
                    get_jwt_identity()
                    if role_name == "FACULTY"
                    else None
                ),
            )
        except Exception as exc:
            if exc.__class__.__name__ == "NotFound":
                abort(404, message=str(exc))
            if exc.__class__.__name__ == "Forbidden":
                abort(403, message=str(exc))
            raise

    @blp.doc(
        summary="Update timetable slot",
        description="ADMIN only. Updates an existing active timetable slot.",
        security=[{"bearerAuth": []}],
    )
    @blp.arguments(TimetableSlotUpdateSchema)
    @blp.response(200, TimetableSlotResponseSchema)
    @role_required("ADMIN")
    def patch(self, data, slot_id):
        try:
            return update_timetable_slot(slot_id, data)
        except TimetableConflictError as exc:
            abort(409, message=str(exc))
        except TimetableValidationError as exc:
            abort(422, message=str(exc))
        except Exception as exc:
            if exc.__class__.__name__ == "NotFound":
                abort(404, message=str(exc))
            raise


@blp.route("/timetable/slots/<uuid:slot_id>/cancel")
class TimetableSlotCancelResource(MethodView):

    @blp.doc(
        summary="Cancel timetable slot",
        description="ADMIN only. Cancels a slot without deleting its history.",
        security=[{"bearerAuth": []}],
    )
    @blp.response(200, TimetableSlotResponseSchema)
    @role_required("ADMIN")
    def post(self, slot_id):
        try:
            return cancel_timetable_slot(slot_id)
        except TimetableValidationError as exc:
            abort(409, message=str(exc))
        except Exception as exc:
            if exc.__class__.__name__ == "NotFound":
                abort(404, message=str(exc))
            raise


@blp.route("/timetable/sessions")
class ClassSessionCollectionResource(MethodView):

    @blp.doc(
        summary="Create a dated class session",
        description=(
            "Creates one occurrence of an active weekly timetable slot. "
            "The meeting must match the slot weekday and effective dates."
        ),
        security=[{"bearerAuth": []}],
    )
    @blp.arguments(ClassSessionCreateSchema)
    @blp.response(201, ClassSessionResponseSchema)
    @role_required("ADMIN", "FACULTY")
    def post(self, data):
        try:
            return create_class_session(data, get_jwt_identity())
        except NotFound as exc:
            abort(404, message=str(exc))
        except Forbidden as exc:
            abort(403, message=str(exc))
        except TimetableConflictError as exc:
            abort(409, message=str(exc))
        except TimetableValidationError as exc:
            abort(422, message=str(exc))

    @blp.doc(
        summary="List dated class sessions",
        description=(
            "ADMIN can view all class sessions. FACULTY can view sessions "
            "for their assigned offerings."
        ),
        security=[{"bearerAuth": []}],
    )
    @blp.arguments(ClassSessionQuerySchema, location="query")
    @blp.response(200, ClassSessionResponseSchema(many=True))
    @role_required("ADMIN", "FACULTY")
    def get(self, query):
        return get_class_sessions(
            offering_id=query.get("offering_id"),
            start_date=query.get("start_date"),
            end_date=query.get("end_date"),
            status=query.get("status"),
            user_id=get_jwt_identity(),
        )


@blp.route("/timetable/sessions/<uuid:session_id>/held")
class ClassSessionHeldResource(MethodView):

    @blp.doc(
        summary="Mark a class session as held",
        description=(
            "Snapshots currently enrolled students for the meeting. "
            "Attendance can be recorded after this action."
        ),
        security=[{"bearerAuth": []}],
    )
    @blp.response(200, ClassSessionResponseSchema)
    @role_required("ADMIN", "FACULTY")
    def post(self, session_id):
        try:
            return mark_class_session_held(
                session_id,
                get_jwt_identity(),
            )
        except NotFound as exc:
            abort(404, message=str(exc))
        except Forbidden as exc:
            abort(403, message=str(exc))
        except TimetableConflictError as exc:
            abort(409, message=str(exc))
        except TimetableValidationError as exc:
            abort(422, message=str(exc))


@blp.route("/timetable/sessions/<uuid:session_id>/finalize-attendance")
class ClassSessionAttendanceFinalizeResource(MethodView):

    @blp.doc(
        summary="Finalize class-session attendance",
        description=(
            "Finalizes the attendance register only after every student "
            "in the session's enrollment snapshot has a recorded status."
        ),
        security=[{"bearerAuth": []}],
    )
    @blp.response(200, ClassSessionResponseSchema)
    @role_required("ADMIN", "FACULTY")
    def post(self, session_id):
        try:
            return finalize_class_session_attendance(
                session_id,
                get_jwt_identity(),
            )
        except NotFound as exc:
            abort(404, message=str(exc))
        except Forbidden as exc:
            abort(403, message=str(exc))
        except TimetableConflictError as exc:
            abort(409, message=str(exc))
        except TimetableValidationError as exc:
            abort(422, message=str(exc))


@blp.route("/timetable/sessions/<uuid:session_id>/cancel")
class ClassSessionCancelResource(MethodView):

    @blp.doc(
        summary="Cancel a scheduled class session",
        description="Cancels a meeting without deleting its record.",
        security=[{"bearerAuth": []}],
    )
    @blp.response(200, ClassSessionResponseSchema)
    @role_required("ADMIN", "FACULTY")
    def post(self, session_id):
        try:
            return cancel_class_session(session_id, get_jwt_identity())
        except NotFound as exc:
            abort(404, message=str(exc))
        except Forbidden as exc:
            abort(403, message=str(exc))
        except TimetableConflictError as exc:
            abort(409, message=str(exc))
