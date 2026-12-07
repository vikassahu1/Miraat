from enum import StrEnum


class SessionState(StrEnum):
    CONSENT = "consent"
    INTAKE = "intake"
    REFINE = "refine"
    INSTRUMENT = "instrument"
    REPORT = "report"
    CRISIS = "crisis"
    OUT_OF_SCOPE = "out_of_scope"
    ABANDONED = "abandoned"
