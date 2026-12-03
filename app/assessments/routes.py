from flask.views import MethodView
from flask_smorest import Blueprint, abort
from flask_jwt_extended import get_jwt_identity
from app.auth.permissions import role_required
from app.auth.repository import get_user_by_id
from app.assessments.schemas import (
    AssessmentCreateSchema,
    AssessmentUpdateSchema,
    AssessmentResponseSchema,
    AssessmentQuerySchema,
    AssessmentPaginatedResponseSchema,
    AssessmentParticipationUpdateSchema,
    AssessmentParticipationRosterSchema,
)
from app.assessments.service import (
    create_assessment,
    update_assessment,
    get_assessment_for_user,
    list_assessments_for_user,
    AssessmentNotFoundError,
    OfferingNotFoundError,
    InvalidAssessmentError,
    DuplicateAssessmentError,
    AssessmentAccessDeniedError,
    capture_assessment_participation_roster,
    get_assessment_participation_roster,
    update_assessment_participation,
    finalize_assessment_participation_roster,
    ParticipationRosterNotFoundError,
    DuplicateParticipationRosterError,
    InvalidParticipationRosterError,
)


blp = Blueprint(
    "Assessments",
    __name__,
    url_prefix="/assessments",
    description="Assessment management.",
)


def get_current_user_role():

    user = get_user_by_id(
        get_jwt_identity()
    )

    if user is None or user.role is None:
        abort(
            401,
            message="Authenticated user or role was not found.",
        )

    return user.role.role_name.strip().upper()


@blp.route("")
class AssessmentCollectionResource(MethodView):

    @blp.doc(
        summary="Create an assessment",
        description=(
            "ADMIN can create assessments for all course offerings. "
            "FACULTY can create assessments only for assigned offerings. "
            "The offering must be OPEN and its semester and academic year "
            "must be ACTIVE."
        ),
        security=[{"bearerAuth": []}],
    )
    @blp.arguments(AssessmentCreateSchema)
    @blp.response(201, AssessmentResponseSchema)
    @role_required("ADMIN", "FACULTY")
    def post(self, data):

        try:
            return create_assessment(
                data=data,
                actor_user_id=get_jwt_identity(),
                actor_role=get_current_user_role(),
            )

        except OfferingNotFoundError as exc:
            abort(404, message=str(exc))

        except DuplicateAssessmentError as exc:
            abort(409, message=str(exc))

        except InvalidAssessmentError as exc:
            abort(422, message=str(exc))

        except AssessmentAccessDeniedError as exc:
            abort(403, message=str(exc))


    @blp.doc(
        summary="List assessments",
        description=(
            "Returns paginated assessments. ADMIN can view all assessments. "
            "FACULTY can view assessments only for their assigned offerings. "
            "Supports filtering by offering, course, assessment type, "
            "academic year and semester."
        ),
        security=[{"bearerAuth": []}],
    )
    @blp.arguments(
        AssessmentQuerySchema,
        location="query",
    )
    @blp.response(
        200,
        AssessmentPaginatedResponseSchema,
    )
    @role_required("ADMIN", "FACULTY")
    def get(self, query_args):

        try:
            return list_assessments_for_user(
                actor_user_id=get_jwt_identity(),
                actor_role=get_current_user_role(),
                page=query_args["page"],
                per_page=query_args["per_page"],
                offering_id=query_args.get("offering_id"),
                course_id=query_args.get("course_id"),
                assessment_type=query_args.get("assessment_type"),
                academic_year=query_args.get("academic_year"),
                semester=query_args.get("semester"),
            )

        except AssessmentAccessDeniedError as exc:
            abort(403, message=str(exc))


@blp.route("/<uuid:assessment_id>")
class AssessmentDetailResource(MethodView):

    @blp.doc(
        summary="Get assessment by UUID",
        description=(
            "ADMIN can view any assessment. FACULTY can view "
            "assessments belonging to their assigned offerings."
        ),
        security=[{"bearerAuth": []}],
    )
    @blp.response(
        200,
        AssessmentResponseSchema,
    )
    @role_required("ADMIN", "FACULTY")
    def get(self, assessment_id):

        try:
            return get_assessment_for_user(
                assessment_id=assessment_id,
                actor_user_id=get_jwt_identity(),
                actor_role=get_current_user_role(),
            )

        except AssessmentNotFoundError as exc:
            abort(404, message=str(exc))

        except AssessmentAccessDeniedError as exc:
            abort(403, message=str(exc))

    @blp.doc(
        summary="Update assessment",
        description=(
            "ADMIN can update any assessment. FACULTY can update "
            "assessments belonging to their assigned offerings. "
            "The offering association cannot be changed."
        ),
        security=[{"bearerAuth": []}],
    )
    @blp.arguments(AssessmentUpdateSchema)
    @blp.response(200, AssessmentResponseSchema)
    @role_required("ADMIN", "FACULTY")
    def patch(self, data, assessment_id):
        try:
            return update_assessment(
                assessment_id=assessment_id,
                data=data,
                actor_user_id=get_jwt_identity(),
                actor_role=get_current_user_role(),
            )
        except AssessmentNotFoundError as exc:
            abort(404, message=str(exc))
        except DuplicateAssessmentError as exc:
            abort(409, message=str(exc))
        except InvalidAssessmentError as exc:
            abort(422, message=str(exc))
        except AssessmentAccessDeniedError as exc:
            abort(403, message=str(exc))


@blp.route("/<uuid:assessment_id>/participation-roster")
class AssessmentParticipationRosterResource(MethodView):
    @blp.doc(
        summary="Capture assessment participation roster",
        description=(
            "Snapshots students currently ENROLLED in the assessment's "
            "offering. Capture before or on the assessment date; historical "
            "rosters are not inferred."
        ),
        security=[{"bearerAuth": []}],
    )
    @blp.response(201, AssessmentParticipationRosterSchema)
    @role_required("ADMIN", "FACULTY")
    def post(self, assessment_id):
        try:
            return capture_assessment_participation_roster(
                assessment_id=assessment_id,
                actor_user_id=get_jwt_identity(),
                actor_role=get_current_user_role(),
            )
        except AssessmentNotFoundError as exc:
            abort(404, message=str(exc))
        except DuplicateParticipationRosterError as exc:
            abort(409, message=str(exc))
        except InvalidParticipationRosterError as exc:
            abort(422, message=str(exc))
        except AssessmentAccessDeniedError as exc:
            abort(403, message=str(exc))

    @blp.doc(
        summary="Get assessment participation roster",
        security=[{"bearerAuth": []}],
    )
    @blp.response(200, AssessmentParticipationRosterSchema)
    @role_required("ADMIN", "FACULTY")
    def get(self, assessment_id):
        try:
            return get_assessment_participation_roster(
                assessment_id=assessment_id,
                actor_user_id=get_jwt_identity(),
                actor_role=get_current_user_role(),
            )
        except AssessmentNotFoundError as exc:
            abort(404, message=str(exc))
        except ParticipationRosterNotFoundError as exc:
            abort(404, message=str(exc))
        except InvalidParticipationRosterError as exc:
            abort(422, message=str(exc))
        except AssessmentAccessDeniedError as exc:
            abort(403, message=str(exc))


@blp.route(
    "/<uuid:assessment_id>/participation-roster/<uuid:enrollment_id>"
)
class AssessmentParticipationResource(MethodView):
    @blp.doc(
        summary="Record assessment participation",
        description=(
            "Records ATTENDED, ABSENT, or EXCUSED for a student in the "
            "captured roster. PENDING is never interpreted as an absence."
        ),
        security=[{"bearerAuth": []}],
    )
    @blp.arguments(AssessmentParticipationUpdateSchema)
    @blp.response(200, AssessmentParticipationRosterSchema)
    @role_required("ADMIN", "FACULTY")
    def patch(self, data, assessment_id, enrollment_id):
        try:
            return update_assessment_participation(
                assessment_id=assessment_id,
                enrollment_id=enrollment_id,
                status=data["status"],
                actor_user_id=get_jwt_identity(),
                actor_role=get_current_user_role(),
            )
        except AssessmentNotFoundError as exc:
            abort(404, message=str(exc))
        except ParticipationRosterNotFoundError as exc:
            abort(404, message=str(exc))
        except InvalidParticipationRosterError as exc:
            abort(422, message=str(exc))
        except AssessmentAccessDeniedError as exc:
            abort(403, message=str(exc))


@blp.route("/<uuid:assessment_id>/participation-roster/finalize")
class FinalizeAssessmentParticipationRosterResource(MethodView):
    @blp.doc(
        summary="Finalize assessment participation roster",
        description=(
            "Finalizes only when every captured participant has an explicit "
            "ATTENDED, ABSENT, or EXCUSED state. Finalized rosters are "
            "immutable."
        ),
        security=[{"bearerAuth": []}],
    )
    @blp.response(200, AssessmentParticipationRosterSchema)
    @role_required("ADMIN", "FACULTY")
    def post(self, assessment_id):
        try:
            return finalize_assessment_participation_roster(
                assessment_id=assessment_id,
                actor_user_id=get_jwt_identity(),
                actor_role=get_current_user_role(),
            )
        except AssessmentNotFoundError as exc:
            abort(404, message=str(exc))
        except ParticipationRosterNotFoundError as exc:
            abort(404, message=str(exc))
        except InvalidParticipationRosterError as exc:
            abort(422, message=str(exc))
        except AssessmentAccessDeniedError as exc:
            abort(403, message=str(exc))
