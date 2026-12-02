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
| Assignment on-time, late, and missing rates | For published assignments whose deadline has passed, use currently `ENROLLED` students in the offering as eligible assignment-submission pairs. Submitted rows are classified by `is_late`; missing is eligible pairs minus submissions. | Each rate is `null` if there are no eligible pairs |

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

## Metrics intentionally not reported yet

- A missing assessment-result row does **not** mean the student missed the
  assessment. Missing-assessment KPIs require an explicit participation
  register/state (for example attended, absent, or excused) and an eligible
  assessment roster. Until then, absence is not inferred.
- Current enrollment status cannot reconstruct historical enrollment
  populations. Retention, dropout, historical active-headcount trends, and
  historical assignment denominators require enrollment lifecycle history.
  Existing rows must not be backfilled with invented historical transitions.
- Enrollment-intake trends may use immutable `created_at` timestamps, but they
  represent new enrollment records, not historical active-population totals.
- Assignment rates for historical periods use the currently enrolled
  population until enrollment-as-of-deadline history is available; they must
  not be represented as historical cohort rates.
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
