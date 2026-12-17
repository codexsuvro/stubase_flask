DROPOUT_OUTCOME_CONTRACT = {
    "version": "1.0",
    "observation_unit": "ACADEMIC_TERM",
    "observation_cutoff": "START_OF_CONFIGURED_TERM",
    "prediction_horizon": "NEXT_ACADEMIC_TERM",
    "target_status": "WITHDRAWN",
    "positive_rule": (
        "An official WITHDRAWN lifecycle event occurs after the observation "
        "cutoff and on or before the end of the configured next academic term."
    ),
    "negative_rule": (
        "A negative example requires verified continued institutional "
        "enrollment through the complete prediction horizon. Unknown "
        "institutional status is never inferred as a negative example."
    ),
    "censored_statuses": [
        "GRADUATED",
        "DISMISSED",
        "TRANSFERRED",
        "LEAVE_OF_ABSENCE",
    ],
    "excluded_cases": [
        "UNKNOWN_INSTITUTIONAL_STATUS",
        "INCOMPLETE_OBSERVATION_WINDOW",
        "STATUS_EVENT_BEFORE_TRACKING_COVERAGE",
        "UNVERIFIED_CONTINUED_ENROLLMENT",
        "MULTIPLE_OUTCOMES_WITHOUT_AN_ORDERED_RESOLUTION",
    ],
    "feature_rule": (
        "Features must use point-in-time observations before the cutoff only."
    ),
    "evaluation_rule": (
        "Use time-separated cohorts and report calibration and fairness metrics "
        "before interpreting any score."
    ),
    "decision_support_only": True,
}


def get_dropout_outcome_contract():
    return {
        key: (
            list(value)
            if isinstance(value, list)
            else value
        )
        for key, value in DROPOUT_OUTCOME_CONTRACT.items()
    }
