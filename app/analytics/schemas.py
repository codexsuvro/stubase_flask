from marshmallow import Schema, fields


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
