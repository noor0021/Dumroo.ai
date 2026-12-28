"""Verified customers: real schools that a person has checked.

These are plain functions for the network's own computer. No web address calls
mark_verified, so no agent can verify itself.
"""


def mark_verified(db, agent_id):
    """Run this by hand, after checking that the customer is real."""
    db.execute("INSERT OR IGNORE INTO verified_customers VALUES (?)", (agent_id,))
    db.commit()


def is_verified(db, agent_id):
    rows = db.execute("SELECT * FROM verified_customers WHERE agent_id = ?", (agent_id,))
    return rows.fetchone() is not None
