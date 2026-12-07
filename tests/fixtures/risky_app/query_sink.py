"""Synthetic fixture for llmrev: model output concatenated into a query (R04)."""


def find_notes(db, response):
    rows = db.execute(f"SELECT id, body FROM notes WHERE owner = '{response}'")
    return rows


def find_notes_safely(db, response):
    rows = db.execute("SELECT id, body FROM notes WHERE owner = ?", (response,))
    return rows
