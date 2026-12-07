"""These tests document v2 vulnerabilities and pass today.

Step 1.6 fixes them and inverts each test to assert the request is refused.
"""

import json

from .conftest import FAKE_OPENING

VICTIM = "victim_user"


def add_history_record(backend_main, db_session, user_name=VICTIM):
    from core_logic.Data.database import TestHistory

    record = TestHistory(
        user_name=user_name,
        encrypted_session_data="ciphertext",
        encrypted_final_report="ciphertext",
    )
    db_session.add(record)
    db_session.commit()
    return record


def test_v2_allows_reading_another_users_history_without_credentials(
    backend_main, db_session, client
):
    record = add_history_record(backend_main, db_session)

    response = client.get("/api/v1/history/user-history", params={"user_name": VICTIM})

    assert response.status_code == 200
    assert [item["test_id"] for item in response.json()] == [record.test_id]


def test_v2_allows_deleting_another_users_record_without_credentials(
    backend_main, db_session, client
):
    from core_logic.Data.database import TestHistory

    record = add_history_record(backend_main, db_session)

    response = client.delete(f"/api/v1/history/{record.test_id}", params={"user_name": VICTIM})

    assert response.status_code == 200
    assert db_session.query(TestHistory).count() == 0


def test_v2_accepts_forged_session_state_on_submit(backend_main, db_session, client):
    from core_logic.Data.database import TestHistory

    forged_session = {
        "session_id": "forged",
        "status": "assessing",
        "conversation_history": [],
        "final_category": "Generalized_Anxiety_Disorder",
    }
    form = {"session_data_json": json.dumps(forged_session), "username": VICTIM}
    form.update({f"answer_{item}": "0" for item in range(1, 8)})

    response = client.post("/ui/submit_assessment", data=form)

    assert response.status_code == 200
    assert FAKE_OPENING in response.text
    saved = db_session.query(TestHistory).filter_by(user_name=VICTIM).count()
    assert saved == 1
