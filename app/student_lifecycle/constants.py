STUDENT_STATUSES = (
    "ACTIVE",
    "LEAVE_OF_ABSENCE",
    "WITHDRAWN",
    "DISMISSED",
    "GRADUATED",
    "TRANSFERRED",
)

STUDENT_STATUS_TRANSITIONS = {
    "ACTIVE": {
        "LEAVE_OF_ABSENCE",
        "WITHDRAWN",
        "DISMISSED",
        "GRADUATED",
        "TRANSFERRED",
    },
    "LEAVE_OF_ABSENCE": {
        "ACTIVE",
        "WITHDRAWN",
        "DISMISSED",
        "GRADUATED",
        "TRANSFERRED",
    },
    "WITHDRAWN": {"ACTIVE"},
    "DISMISSED": {"ACTIVE"},
    "GRADUATED": set(),
    "TRANSFERRED": {"ACTIVE"},
}
