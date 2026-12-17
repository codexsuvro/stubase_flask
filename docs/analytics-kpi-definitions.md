# StuBase Academic KPI Definitions

**Contract version:** 1.0  
**Status:** Frozen for the initial deterministic academic KPI API

KPI values are computed by the application/database. An LLM is not a source of
metric values. The API returns `null` for a percentage or average whose
denominator is zero; it does not substitute zero or infer missing events.

## Scope and periods

- `semester_id` scopes to that semester. If both semester and academic-year IDs
  are supplied, they must refer to the same year.
- `academic_year_id` scopes to all semesters in that year.
- `department_id` includes offerings whose course belongs to that department.
- With no period filter, the API uses the sole unambiguous semester whose
  semester and academic-year statuses are both `ACTIVE`. If that period cannot
  be resolved unambiguously, callers must specify a period.
- All-time institution totals and period-scoped performance metrics are
  different measures and must be labelled separately in dashboards.

## Initial KPI formulas

| KPI | Formula and population | Zero-data behavior |
|---|---|---|
| Active course enrollments | Count enrollment records currently `ENROLLED` in offerings in scope. | `0` |
| Active student headcount | Distinct students among those active course enrollments. | `0` |
| Enrollment count by semester | Current `ENROLLED` records and distinct students, grouped by each semester in scope. This is a current snapshot, not a historical snapshot. | `0` for an empty semester |
| New enrollment intake trend | Count all enrollment records by the UTC calendar month of `created_at`, restricted to offerings in scope. Count remains after later status changes. This measures gross enrollment creation, not net active enrollment, retention, or dropout. | `0` |
| Offering fill rate | Active enrolled seats in `OPEN` or `CLOSED` offerings divided by their summed capacity, multiplied by 100. Cancelled offerings are excluded from both numerator and denominator. | `null` if summed capacity is zero |
| Waitlist backlog | Count waitlist entries currently `WAITING` in offerings in scope. | `0` |
| Attendance register coverage | Recorded student-meetings divided by expected student-meetings, multiplied by 100. | `null` if no expected meetings |
| Attendance rate | (`PRESENT` + `LATE`) student-meetings divided by expected student-meetings, multiplied by 100. | `null` if no expected meetings |
| On-time attendance rate | `PRESENT` student-meetings divided by expected student-meetings, multiplied by 100. | `null` if no expected meetings |
| Published-grade pass rate | Published `PASS` grades divided by published `PASS` + `FAIL` grades, multiplied by 100. `INCOMPLETE` is excluded. | `null` if there are no conclusive grades |
| Published-grade distribution | Count and percentage by non-null letter grade among published `PASS` and `FAIL` grades. `INCOMPLETE` is excluded, not a letter-grade bucket. | Empty distribution if no letter grades |
| Credit-weighted term GPA | Sum of (`grade_point` × course credits) divided by the sum of those credits across published `PASS` and `FAIL` course grades. Repeat attempts remain separate enrollment records. | `null` if included credits total zero |
| Assignment on-time, late, and missing rates | For published assignments whose deadline has passed, include enrollment/student pairs with a recorded `ENROLLED` status effective at the deadline. Submitted rows for eligible pairs are classified by `is_late`; missing is eligible pairs minus submissions. Pairs without an event by the deadline are excluded as unknown. | Each rate is `null` if there are no history-supported eligible pairs |

The API implements the enrollment snapshot and intake trend, offering,
waitlist, class-meeting attendance, published-grade pass/GPA/distribution, and
assignment measures. The intake series returns contiguous UTC calendar-month
buckets between its first and last observed enrollment month; gaps are zero,
and an empty population returns an empty list.

## Attendance data rules

- A class meeting is one dated occurrence of a recurring timetable slot.
- Backdated class sessions are not accepted until historical enrollment
  status can be verified.
- Marking it held snapshots the enrollments eligible at register-capture time.
  The snapshot is authoritative for the register; historical membership must
  not be inferred from current enrollment status.
- Only held meetings with finalized registers enter expected-meeting
  denominators. Cancelled and unfinalized meetings are excluded.
- Every roster member must have one `PRESENT`, `LATE`, or `ABSENT` record before
  the register can be finalized.
- `LATE` counts as attended in the attendance rate, but not in the on-time
  rate.
- Legacy date-only attendance remains available to existing attendance
  endpoints, but is not assigned to a class meeting or included in class-meeting
  KPIs.

## Assessment participation data readiness

- An assessment roster snapshots enrollments currently marked `ENROLLED` in
  the assessment's offering. It must be captured before or on the assessment
  date; past rosters cannot be reconstructed from current enrollment status.
- Each captured participant starts as `PENDING`. `ATTENDED`, `ABSENT`, and
  `EXCUSED` are explicit outcomes; `PENDING` is never treated as absence.
- A roster can be finalized only after every participant has an explicit
  outcome. Finalized rosters are immutable.
- Each status change records its previous and new state, actor, and timestamp;
  roster responses expose these events in each entry's `status_history`.
- Participation records are not yet a missing-assessment KPI. That metric
  must be separately defined against finalized rosters and eligible students.

## Rules-based at-risk insights

- Rules-based at-risk indicators are separate evidence signals, not a
  weighted score or prediction. A currently `ENROLLED` student is returned
  when at least one scoped signal is present:
  - Low attendance: attended (`PRESENT` or `LATE`) meetings divided by expected
    enrollment-snapshot meetings is below 75% for a course offering. Only held
    sessions with finalized registers count; legacy date-only attendance is
    excluded. The threshold matches the existing attendance-shortage default.
  - Published failing grade: at least one `PUBLISHED` course grade has
    `result_status = FAIL`. Draft, unpublished, and `INCOMPLETE` grades do not
    trigger this signal.
  - Missed assessment: at least one enrollment entry is `ABSENT` on a
    finalized assessment roster. `PENDING` and `EXCUSED` do not count, and a
    missing assessment-result row is never used as evidence.
  - Missing assignment: at least one `PUBLISHED` assignment is past its
    deadline and has no submission row for the student. Eligibility is based
    on the latest recorded enrollment status effective at the assignment
    deadline. Enrollment/deadline pairs without a status event by that time
    are excluded; their history is unknown and is not inferred from current
    status.
- The admin-only `GET /analytics/insights/at-risk` API accepts the same
  academic-year, semester, and department scope as the academic KPI endpoint,
  plus pagination. Its response includes evidence for each indicator and
  counts describing source-data coverage. Zero coverage means an indicator
  cannot be evaluated; it does not mean the student has no risk.
- These indicators are prompts for staff review, not diagnoses, definitive
  judgments, or validated dropout predictions. The API does not calculate a
  combined score. Dropout-risk ML remains deferred until historical outcomes
  are suitable for time-separated validation and fairness/calibration checks.
- At-risk assignment coverage reports the count of enrollment/deadline pairs
  with recorded status history. A zero count means the missing-assignment
  signal cannot be evaluated from known historical eligibility.
- At-risk insights evaluate current course enrollments for institutionally
  `ACTIVE` students. Legacy students whose institutional status is unknown are
  retained for compatibility; known non-active statuses are excluded.

## Student-level outcome tracking and ML readiness

- Institutional student lifecycle status is distinct from course enrollment
  status and user-account activation. Status values are `ACTIVE`,
  `LEAVE_OF_ABSENCE`, `WITHDRAWN`, `DISMISSED`, `GRADUATED`, and `TRANSFERRED`.
- New student profiles start an auditable status timeline. Existing profiles
  remain unknown until an official status is recorded; no historical status or
  outcome is inferred from course enrollments, grades, account activation, or
  missing activity.
- Status events record the actor, effective timestamp, and reason. Tracking
  coverage begins at the first event; events are not backfilled by migration.
  Effective timestamps must not be in the future because the recorded status
  becomes the student's current institutional status immediately. Historical
  effective dates remain an explicit admin assertion and should be entered
  only from verified institutional records.
  Course-level enrollment transitions remain separate and are not changed
  automatically by an institutional status event.
- The proposed ML target is an official `WITHDRAWN` event during the next
  academic term after an observation cutoff. A negative example requires
  verified continued student enrollment through that horizon. `GRADUATED`,
  `DISMISSED`, `TRANSFERRED`, approved leave, and incomplete observation
  windows are separate or censored outcomes, not automatically negative
  examples.
- The outcome contract is frozen at version `1.0` and is exposed by
  `GET /analytics/readiness` under `dropout_ml.outcome_contract`. `WITHDRAWN`
  is the positive label; continued verified enrollment through the full next
  term is the negative label; competing official statuses and unknown history
  are censored or excluded. Features must be point-in-time observations before
  the cutoff, and model validation must use time-separated cohorts.
- Do not train or claim predictive validity until the reporting period is
  institutionally verified against the academic calendar, the outcome
  definition is institutionally verified, and enough real student histories
  exist for time-separated validation and calibration.
  Synthetic records may exercise code paths in an isolated development
  environment only; they are not training evidence for institutional decisions.
- Ollama/Qwen is not the source of labels, features, scores, or decisions.
  If a future explainer is enabled, it may summarize sanitized aggregates only.

## Analytics data-readiness report

- The admin-only `GET /analytics/readiness` endpoint provides a read-only,
  institution-wide summary of academic-calendar dates/statuses and source
  coverage for student and enrollment lifecycle events, class sessions,
  assessment rosters, and course grades.
- Calendar status is operational: `ACTIVE` means the year or semester is
  enabled for workflows such as offering and enrollment management. It does
  not by itself mean instruction has started. The report therefore provides
  date phase (`NOT_STARTED`, `IN_PROGRESS`, or `ENDED`) separately and does
  not flag a future `ACTIVE` period as an error.
- A `PLANNED` period whose start date has arrived is reported as informational,
  since it may be intentionally held closed. A `COMPLETED` period whose end
  date is still in the future is an error requiring correction. Findings do
  not otherwise infer which date or status is correct.
- A future `COMPLETED` semester can be corrected to `PLANNED` only when it has
  no linked database records. Completed semesters with linked records remain
  terminal; the readiness report itself never changes calendar data.
- Coverage values are raw row counts. A missing roster, unfinalized register,
  draft grade, or zero lifecycle-event count is not interpreted as evidence
  that a student did not participate or leave.
- The report counts students with any lifecycle history separately from
  students with a known current status. It also reports participant-level
  records in finalized attendance sessions and finalized assessment rosters;
  raw sessions and rosters alone do not indicate finalized outcome coverage.
- The report explicitly keeps dropout ML deferred. Its counts do not set a
  minimum sample size or establish predictive validity.
- At-risk exports are administrator-only PDF and XLSX downloads. They use the
  same academic-year, semester, and department scope as the at-risk API and
  include all flagged students, not only a pagination page. Exports preserve
  evidence and source-data coverage; they do not calculate a combined score
  or convert staff-review indicators into a dropout prediction.

## Metrics intentionally not reported yet

- A missing assessment-result row does **not** mean the student missed the
  assessment. Missing-assessment KPIs require a finalized participation
  register and an eligible assessment roster; absence is not inferred from
  missing result rows.
- Current enrollment status cannot reconstruct historical enrollment
  populations. Lifecycle events are recorded going forward, but existing rows
  have incomplete history and must not be backfilled with invented transitions.
  Retention, dropout, and historical active-headcount reporting must use only
  populations with verified lifecycle coverage. Assignment denominators use
  enrollment status events effective at each deadline; legacy pairs without
  such an event remain unknown and are excluded.
- Enrollment-intake trends may use immutable `created_at` timestamps, but they
  represent new enrollment records, not historical active-population totals.
- Assignment rates for historical periods use only enrollment/student pairs
  with status history through each deadline. Incomplete legacy history is
  excluded rather than inferred, so rates can be unavailable until adequate
  coverage exists.
- Class-meeting attendance rates remain `null` until dated sessions and
  finalized registers have been recorded. Legacy date-only rows are not used
  to manufacture those denominators.

## Dashboard and decision-support rules

- Preserve existing all-time institution totals as clearly labelled
  all-time measures; do not combine them with term-scoped KPIs.
- The admin dashboard retains its existing institution-wide measures.
  `legacy_metrics_scope` identifies their population and time basis.
  Supplying an academic-year, semester, or department filter adds a separate
  `period_academic_kpis` object; its `filters` identify the scope.
- Official pass rates and GPA use published course grades, not raw assessment
  marks.
- Rules-based at-risk indicators must show their evidence and remain staff
  decision support.
- Dropout-risk ML requires validated, time-separated historical outcomes and
  fairness/calibration checks.
- Any optional LLM explainer may summarize sanitized aggregates only; it must
  not calculate metrics or receive identifiable student records.
