"""How trust is counted, and what it allows. Only plain sums, no database."""

PENALTIES = ("false work", "fake reviews")  # each of these cuts trust in half


def count_trust(receipts):
    """Go through the receipts in order: good work adds points, cheating halves."""
    trust = 0
    for receipt in receipts:
        if receipt["result"] in PENALTIES:
            trust = trust / 2
        else:
            trust = trust + receipt["points"]
    return trust


def count_failures(receipts):
    """Failed jobs, only from verified customers, so enemies can't make them up."""
    failures = 0
    for receipt in receipts:
        failed = receipt["result"] in ("false work", "honest mistake")
        if failed and receipt["verified_customer"]:
            failures += 1
    return failures


def job_limit(trust):
    """Biggest job an agent may take: a quarter of its trust, but at least 1."""
    limit = int(trust / 4)
    if limit < 1:
        return 1
    return limit


def get_score(trust, suspended):
    """The score people see, from 0 to 100. Early trust counts most."""
    if suspended:
        return 0
    return round(100 * trust / (trust + 5))
