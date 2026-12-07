import json
from pathlib import Path

import pytest

from core_logic.Assessment.test_inference import get_inference

TEST_DATA_PATH = (
    Path(__file__).resolve().parents[2] / "core_logic" / "Assessment" / "test_data.json"
)
TEST_DATA = json.loads(TEST_DATA_PATH.read_text())

PHQ9 = "Patient Health Questionnaire (PHQ-9)"
GAD7 = "Generalized Anxiety Disorder 7 (GAD-7)"
PCL5 = "PTSD Checklist for DSM-5 (PCL-5)"
AUDIT = "Alcohol Use Disorders Identification Test (AUDIT)"
DAST10 = "Drug Abuse Screening Test (DAST-10)"
MSI_BPD = "McLean Screening Instrument for Borderline Personality Disorder (MSI-BPD)"

v2_scoring_bug = pytest.mark.xfail(strict=True, reason="v2 scoring bug")


def posted_answers(bank, pick):
    """Answers shaped like the form posts them: str question id -> option_id."""
    return {
        str(question["question_id"]): pick(option["option_id"] for option in question["options"])
        for question in TEST_DATA[bank]
    }


def score(test_name, answers):
    return get_inference(test_name, answers)[0]


@v2_scoring_bug
def test_phq9_all_lowest_scores_0():
    assert score(PHQ9, posted_answers("phq9_questions", min)) == 0


@v2_scoring_bug
def test_phq9_all_highest_scores_27():
    assert score(PHQ9, posted_answers("phq9_questions", max)) == 27


@v2_scoring_bug
def test_gad7_all_highest_scores_21():
    assert score(GAD7, posted_answers("gad7_questions", max)) == 21


@v2_scoring_bug
def test_pcl5_all_highest_scores_80():
    assert score(PCL5, posted_answers("pcl5_questions", max)) == 80


@v2_scoring_bug
def test_audit_all_highest_scores_40():
    assert score(AUDIT, posted_answers("audit_questions", max)) == 40


@v2_scoring_bug
def test_dast10_all_yes_except_reverse_item_3_scores_10():
    # Option ids: No = 0, Yes = 1. Item 3 is reverse-scored, so "No" earns the point.
    answers = {str(item): 1 for item in range(1, 11)}
    answers["3"] = 0
    assert score(DAST10, answers) == 10


@v2_scoring_bug
def test_msi_bpd_all_yes_scores_10():
    # Option ids: Yes = 0, No = 1.
    answers = {str(item): 0 for item in range(1, 11)}
    assert score(MSI_BPD, answers) == 10
