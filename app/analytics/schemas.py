from marshmallow import Schema, fields, validate


class AcademicKpiQuerySchema(Schema):
    academic_year_id = fields.UUID(allow_none=True)
    semester_id = fields.UUID(allow_none=True)
    department_id = fields.UUID(allow_none=True)


class SemesterKpiSchema(Schema):
    semester_id = fields.UUID()
    semester_name = fields.String()
    semester_number = fields.Integer()
    active_course_enrollments = fields.Integer()
    active_student_headcount = fields.Integer()


class EnrollmentIntakeMonthSchema(Schema):
    month = fields.String()
    enrollment_count = fields.Integer()


class PublishedGradeDistributionSchema(Schema):
    letter_grade = fields.String()
    grade_count = fields.Integer()
    percentage = fields.Float()


class AcademicKpiFiltersSchema(Schema):
    academic_year_id = fields.UUID(allow_none=True)
    academic_year_name = fields.String(allow_none=True)
    semester_id = fields.UUID(allow_none=True)
    semester_name = fields.String(allow_none=True)
    department_id = fields.UUID(allow_none=True)
    period_start = fields.Date(allow_none=True)
    period_end = fields.Date(allow_none=True)


class AcademicKpiMetricsSchema(Schema):
    active_student_headcount = fields.Integer()
    active_course_enrollments = fields.Integer()
    offering_enrolled_seats = fields.Integer()
    offering_capacity = fields.Integer()
    offering_fill_rate_pct = fields.Float(allow_none=True)
    waiting_list_entries = fields.Integer()
    finalized_class_sessions = fields.Integer()
    held_unfinalized_class_sessions = fields.Integer()
    scheduled_class_sessions = fields.Integer()
    expected_student_meetings = fields.Integer()
    recorded_student_meetings = fields.Integer()
    attendance_records_coverage_pct = fields.Float(allow_none=True)
    present_student_meetings = fields.Integer()
    late_student_meetings = fields.Integer()
    absent_student_meetings = fields.Integer()
    attendance_rate_pct = fields.Float(allow_none=True)
    on_time_attendance_rate_pct = fields.Float(allow_none=True)
    published_course_grades = fields.Integer()
    pass_count = fields.Integer()
    fail_count = fields.Integer()
    conclusive_grade_count = fields.Integer()
    incomplete_grade_count = fields.Integer()
    course_pass_rate_pct = fields.Float(allow_none=True)
    term_gpa = fields.Decimal(
        as_string=True,
        places=2,
        allow_none=True,
    )
    gpa_weighted_points = fields.Decimal(as_string=True, places=2)
    gpa_credits_included = fields.Integer()
    assignments_due_with_deadline_passed = fields.Integer()
    eligible_assignment_submissions = fields.Integer()
    on_time_assignment_submissions = fields.Integer()
    late_assignment_submissions = fields.Integer()
    missing_assignment_submissions = fields.Integer()
    assignment_on_time_rate_pct = fields.Float(allow_none=True)
    assignment_late_rate_pct = fields.Float(allow_none=True)
    assignment_missing_rate_pct = fields.Float(allow_none=True)


class AcademicKpiResponseSchema(Schema):
    generated_at = fields.DateTime()
    filters = fields.Nested(AcademicKpiFiltersSchema)
    metrics = fields.Nested(AcademicKpiMetricsSchema)
    current_enrollments_by_semester = fields.List(
        fields.Nested(SemesterKpiSchema)
    )
    enrollment_intake_by_month = fields.List(
        fields.Nested(EnrollmentIntakeMonthSchema)
    )
    published_grade_distribution = fields.List(
        fields.Nested(PublishedGradeDistributionSchema)
    )
    methodology = fields.List(fields.String())


class AtRiskInsightsQuerySchema(AcademicKpiQuerySchema):
    page = fields.Integer(
        load_default=1,
        validate=validate.Range(min=1),
    )
    per_page = fields.Integer(
        load_default=50,
        validate=validate.Range(min=1, max=100),
    )


class AtRiskSummarySchema(Schema):
    evaluated_students = fields.Integer()
    flagged_students = fields.Integer()


class AtRiskIndicatorStudentCountsSchema(Schema):
    low_attendance = fields.Integer()
    published_fail_grade = fields.Integer()
    missed_assessment = fields.Integer()
    missing_assignment = fields.Integer()


class AtRiskDataCoverageSchema(Schema):
    active_course_enrollments = fields.Integer()
    active_students = fields.Integer()
    finalized_class_sessions = fields.Integer()
    published_course_grades = fields.Integer()
    finalized_assessment_rosters = fields.Integer()
    overdue_published_assignments = fields.Integer()
    deadline_eligible_assignment_enrollments = fields.Integer()


class AtRiskEvidenceSchema(Schema):
    indicator = fields.String()
    course_code = fields.String(allow_none=True)
    course_name = fields.String(allow_none=True)
    offering_id = fields.UUID(allow_none=True)
    section_code = fields.String(allow_none=True)
    attendance_rate_pct = fields.Float(allow_none=True)
    minimum_required_pct = fields.Float(allow_none=True)
    attended_meetings = fields.Integer(allow_none=True)
    expected_meetings = fields.Integer(allow_none=True)
    result_status = fields.String(allow_none=True)
    letter_grade = fields.String(allow_none=True)
    grade_point = fields.Decimal(
        as_string=True,
        places=2,
        allow_none=True,
    )
    assessment_id = fields.UUID(allow_none=True)
    assessment_name = fields.String(allow_none=True)
    assessment_date = fields.Date(allow_none=True)
    participation_status = fields.String(allow_none=True)
    assignment_id = fields.UUID(allow_none=True)
    assignment_title = fields.String(allow_none=True)
    assignment_due_at = fields.DateTime(allow_none=True)


class AtRiskStudentSchema(Schema):
    student_id = fields.String()
    first_name = fields.String()
    last_name = fields.String()
    evidence = fields.List(fields.Nested(AtRiskEvidenceSchema))


class AtRiskPaginationSchema(Schema):
    page = fields.Integer()
    per_page = fields.Integer()
    total_records = fields.Integer()
    total_pages = fields.Integer()
    has_next = fields.Boolean()
    has_previous = fields.Boolean()


class AtRiskInsightsResponseSchema(Schema):
    generated_at = fields.DateTime()
    filters = fields.Nested(AcademicKpiFiltersSchema)
    summary = fields.Nested(AtRiskSummarySchema)
    indicator_student_counts = fields.Nested(
        AtRiskIndicatorStudentCountsSchema
    )
    data_coverage = fields.Nested(AtRiskDataCoverageSchema)
    pagination = fields.Nested(AtRiskPaginationSchema)
    students = fields.List(fields.Nested(AtRiskStudentSchema))
    methodology = fields.List(fields.String())


class AnalyticsReadinessFindingSchema(Schema):
    code = fields.String()
    message = fields.String()
    severity = fields.String(validate=validate.OneOf(["INFO", "ERROR"]))
    academic_year_name = fields.String(allow_none=True)
    semester_name = fields.String(allow_none=True)


class AnalyticsReadinessSemesterSchema(Schema):
    semester_name = fields.String()
    semester_status = fields.String()
    start_date = fields.Date()
    end_date = fields.Date()
    date_phase = fields.String(
        validate=validate.OneOf(["NOT_STARTED", "IN_PROGRESS", "ENDED"])
    )


class AnalyticsReadinessPeriodSchema(Schema):
    academic_year_name = fields.String()
    academic_year_status = fields.String()
    academic_year_start_date = fields.Date()
    academic_year_end_date = fields.Date()
    academic_year_date_phase = fields.String(
        validate=validate.OneOf(["NOT_STARTED", "IN_PROGRESS", "ENDED"])
    )
    semesters = fields.List(
        fields.Nested(AnalyticsReadinessSemesterSchema)
    )


class AnalyticsCalendarReadinessSchema(Schema):
    as_of_date = fields.Date()
    status = fields.String(
        validate=validate.OneOf(
            ["REVIEW_REQUIRED", "NO_KNOWN_MISMATCHES"]
        )
    )
    periods = fields.List(
        fields.Nested(AnalyticsReadinessPeriodSchema)
    )
    findings = fields.List(
        fields.Nested(AnalyticsReadinessFindingSchema)
    )


class AnalyticsReadinessCoverageSchema(Schema):
    academic_years = fields.Integer()
    semesters = fields.Integer()
    students = fields.Integer()
    students_with_known_institutional_status = fields.Integer()
    student_lifecycle_events = fields.Integer()
    students_with_lifecycle_history = fields.Integer()
    enrollments = fields.Integer()
    enrollments_with_status_history = fields.Integer()
    enrollments_with_initial_status_event = fields.Integer()
    enrollment_status_events = fields.Integer()
    class_sessions = fields.Integer()
    finalized_held_class_sessions = fields.Integer()
    finalized_attendance_roster_entries = fields.Integer()
    attendance_records_in_finalized_sessions = fields.Integer()
    held_unfinalized_class_sessions = fields.Integer()
    past_scheduled_class_sessions = fields.Integer()
    assessments = fields.Integer()
    assessment_rosters = fields.Integer()
    finalized_assessment_rosters = fields.Integer()
    finalized_assessment_participants = fields.Integer()
    assessments_without_rosters = fields.Integer()
    pending_entries_in_open_rosters = fields.Integer()
    published_course_grades = fields.Integer()
    draft_course_grades = fields.Integer()


class AnalyticsReadinessDropoutMlSchema(Schema):
    status = fields.String(validate=validate.OneOf(["DEFERRED"]))
    reason = fields.String()
    outcome_contract = fields.Dict()
    training_ready = fields.Boolean()
    blocking_requirements = fields.List(fields.String())


class AnalyticsReadinessResponseSchema(Schema):
    generated_at = fields.DateTime()
    calendar = fields.Nested(AnalyticsCalendarReadinessSchema)
    coverage = fields.Nested(AnalyticsReadinessCoverageSchema)
    dropout_ml = fields.Nested(AnalyticsReadinessDropoutMlSchema)
    methodology = fields.List(fields.String())
