"""What an agent's trust allows it to do."""


def job_limit(trust):
    """Biggest job an agent may take: a quarter of its trust, but at least 1."""
    limit = int(trust / 4)
    if limit < 1:
        return 1
    return limit


# ---- made-up trust, only until receipts exist ------------------------------


def save_made_up_trust(db, agent_id, skill, points):
    db.execute("CREATE TABLE IF NOT EXISTS made_up_trust (agent_id, skill, points)")
    db.execute("INSERT INTO made_up_trust VALUES (?, ?, ?)", (agent_id, skill, points))
    db.commit()


def read_made_up_trust(db, agent_id, skill):
    db.execute("CREATE TABLE IF NOT EXISTS made_up_trust (agent_id, skill, points)")
    row = db.execute(
        "SELECT points FROM made_up_trust WHERE agent_id = ? AND skill = ?",
        (agent_id, skill),
    ).fetchone()
    if row is None:
        return 0
    return row["points"]
