import structlog

log = structlog.get_logger()

HIGH_RISK_KEYWORDS = [
    "kill myself", "suicide", "suicidal", "end my life", "want to die",
    "no reason to live", "can't go on", "i am hopeless", "self-harm",
    "ending it all", "take my own life","i quit my life"
]

def check_for_crisis(text: str) -> bool:
    lower_text = text.lower()
    for keyword in HIGH_RISK_KEYWORDS:
        if keyword in lower_text:
            log.warning("crisis_keyword_detected")
            return True 
    return False
