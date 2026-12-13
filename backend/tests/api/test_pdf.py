from sqlalchemy import select

from tests.api.conftest import WRITTEN_REFLECTION
from tests.api.test_flow import (
    DEPRESSED,
    answer_all,
    describe,
    start_consented_session,
    use_llm,
)


def finish(browser, value):
    session_id = start_consented_session(browser)
    describe(browser, session_id, DEPRESSED)
    path = f"/api/sessions/{session_id}/questionnaire"
    items = browser.get(path).json()["items"]
    answer_all(browser, session_id, items[:-1], 0)
    answer_all(browser, session_id, items[-1:], value)
    return browser.post(f"{path}/submit").json()


def shared(result):
    return [s["body"] for s in result["sections"] if s["heading"] == "What you shared"]


def test_pdf_is_built_from_the_stored_report_without_the_model(app, browser, monkeypatch):
    from app.api import results

    result = finish(browser, 0)
    llm = use_llm(app)
    rendered = []
    render_pdf = results.render_pdf
    monkeypatch.setattr(
        results, "render_pdf", lambda view: rendered.append(view) or render_pdf(view)
    )

    pdf = browser.get(f"/api/results/{result['id']}/pdf")

    assert pdf.content.startswith(b"%PDF")
    assert llm.prompt_ids == []
    assert [section.model_dump() for section in rendered[0].sections] == result["sections"]


def test_report_includes_what_the_user_shared(browser, db):
    from app.persistence.models import Decision

    result = finish(browser, 0)

    assert shared(result) == [WRITTEN_REFLECTION]
    row = db.scalars(select(Decision).where(Decision.stage == "reflection")).one()
    assert (row.valid, row.fallback_used, row.output_json) == (True, False, {})


def test_submit_still_works_when_the_model_does_not(app, browser):
    session_id = start_consented_session(browser)
    describe(browser, session_id, DEPRESSED)
    use_llm(app)
    path = f"/api/sessions/{session_id}/questionnaire"
    items = browser.get(path).json()["items"]
    answer_all(browser, session_id, items, 0)

    result = browser.post(f"{path}/submit")

    assert result.status_code == 200
    assert shared(result.json()) == []


def test_safety_flag_skips_the_reflection_and_lists_helplines(browser, llm):
    result = finish(browser, 1)

    assert "reflection" not in llm.prompt_ids
    headings = [section["heading"] for section in result["sections"]]
    assert "If you need help now" in headings
    assert "What you shared" not in headings
