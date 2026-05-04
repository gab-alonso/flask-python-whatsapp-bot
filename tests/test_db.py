from services import db


def test_get_thread_returns_none_when_no_record():
    assert db.get_thread("+1234567890") is None


def test_save_and_get_thread():
    db.save_thread("+1234567890", "thread_abc123")
    assert db.get_thread("+1234567890") == "thread_abc123"


def test_save_thread_upserts():
    db.save_thread("+1234567890", "thread_old")
    db.save_thread("+1234567890", "thread_new")
    assert db.get_thread("+1234567890") == "thread_new"


def test_delete_thread():
    db.save_thread("+1234567890", "thread_abc123")
    db.delete_thread("+1234567890")
    assert db.get_thread("+1234567890") is None


def test_delete_thread_no_op_when_missing():
    db.delete_thread("+nonexistent")  # must not raise


def test_is_duplicate_message_first_time_returns_false():
    assert db.is_duplicate_message("msg_001") is False


def test_is_duplicate_message_second_time_returns_true():
    db.is_duplicate_message("msg_001")
    assert db.is_duplicate_message("msg_001") is True


def test_is_duplicate_message_different_ids_not_duplicate():
    db.is_duplicate_message("msg_001")
    assert db.is_duplicate_message("msg_002") is False


def test_is_duplicate_message_purges_old_entries():
    import time
    # Insert a message with a timestamp 25 hours ago
    conn = db._get_conn()
    conn.execute(
        "INSERT INTO processed_messages (message_id, ts) VALUES (?, ?)",
        ("old_msg", int(time.time()) - 90000)
    )
    conn.commit()
    conn.close()
    # Trigger purge by checking a new message
    db.is_duplicate_message("new_msg")
    # Old message purged — re-inserting should succeed (not a duplicate)
    assert db.is_duplicate_message("old_msg") is False
