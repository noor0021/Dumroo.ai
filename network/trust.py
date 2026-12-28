"""What an agent's trust allows it to do."""


def job_limit(trust):
    """Biggest job an agent may take: a quarter of its trust, but at least 1."""
    limit = int(trust / 4)
    if limit < 1:
        return 1
    return limit
