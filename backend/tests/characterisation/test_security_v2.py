"""The v2 history API let anyone read or delete anyone's records. These tests prove it is gone.

Forged session state is still accepted by the old chat flow until step 1.7 moves state to the
server, so that test is expected to fail for now.
"""

import json

import pytest

from .conftest import FAKE_OPENING

VICTIM = "victim_user"


def add_history_record(db_session, user_name=VICTIM):
    from app.persistence.models import TestHistory

    record = TestHistory(
        user_name=user_name,
        encrypted_session_data="ciphertext",
        encrypted_final_report="ciphertext",
    )
    db_session.add(record)
    db_session.commit()
    return record


def test_history_cannot_be_read_by_naming_a_user(db_session, client):
    add_history_record(db_session)

    response = client.get("/api/v1/history/user-history", params={"user_name": VICTIM})

    assert response.status_code == 404


def test_a_record_cannot_be_deleted_by_naming_a_user(db_session, client):
    from app.persistence.models import TestHistory

    record = add_history_record(db_session)

    response = client.delete(f"/api/v1/history/{record.test_id}", params={"user_name": VICTIM})

    assert response.status_code == 404
    assert db_session.query(TestHistory).count() == 1


def submit_forged_session(client):
    forged_session = {
        "session_id": "forged",
        "status": "assessing",
        "conversation_history": [],
        "final_category": "Generalized_Anxiety_Disorder",
    }
    form = {"session_data_json": json.dumps(forged_session)}
    form.update({f"answer_{item}": "0" for item in range(1, 8)})
    return client.post("/ui/submit_assessment", data=form)


def test_submitting_saves_nothing_under_a_client_chosen_name(db_session, client):
    from app.persistence.models import TestHistory

    response = submit_forged_session(client)

    assert response.status_code == 200
    assert db_session.query(TestHistory).count() == 0


@pytest.mark.xfail(strict=True, reason="session state is still held by the browser until 1.7")
def test_forged_session_state_is_refused(client):
    response = submit_forged_session(client)

    assert FAKE_OPENING not in response.text
