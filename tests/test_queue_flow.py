from app.storage.db import DB


def test_queue_insert_and_resolve(tmp_path):
    db = DB(str(tmp_path / "test.sqlite"))
    run_id = db.insert_run("v1", "sample.csv", 10, 1)
    db.insert_queue_items(
        run_id,
        [
            {
                "row_idx": 0,
                "field_name": "birth_date",
                "reason": "NO_MATCH",
                "raw_value": "abc",
                "cleaned_value": "",
                "candidates": [],
                "fail_reason": "no_rule",
                "recommended_value": None,
            }
        ],
    )
    rows = db.list_queue(status="OPEN")
    assert len(rows) == 1
    db.resolve_queue_item(rows[0]["id"], "1990-01-01")
    resolved = db.list_queue(status="RESOLVED")
    assert resolved[0]["chosen_value"] == "1990-01-01"
