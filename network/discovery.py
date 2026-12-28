"""Find the right partner for a job, without a person choosing."""

from network.trust import job_limit

SHORTLIST_SIZE = 3
NEWCOMER_CHANCES = 3  # after this many failed jobs you are not a newcomer any more


def why_not(agent, trust, size, asker_id, avoid_owners):
    """Return the reason an agent can't do the job, or None if it can."""
    limit = job_limit(trust)

    if agent["agent_id"] == asker_id:
        return "is the one asking"
    if agent["suspended_because"]:
        return "is suspended: " + agent["suspended_because"]
    if agent.get("paused"):
        return "is paused by a human"
    if "work" not in agent["permissions"]:
        return "is not allowed to take work"
    if agent["owner_id"] in avoid_owners:
        return "has the same owner as someone already on this job"
    if size > limit:
        return f"trust {trust} allows jobs up to size {limit}, this is size {size}"
    return None


def get_rank(agent):
    """Trust comes first. Stars matter only when trust is equal."""
    return (agent["trust"], agent["stars"])


def no_stars(agent_id):
    return 0


def no_failures(agent_id, skill):
    return 0


def newcomers_first(agents):
    """Move new agents to the front, so they get a chance to earn trust."""
    newcomers = []
    others = []
    for agent in agents:
        still_new = agent["failed_jobs"] < NEWCOMER_CHANCES
        if job_limit(agent["trust"]) == 1 and still_new:
            agent["reason"] = "newcomer, and size-1 jobs go to newcomers first"
            newcomers.append(agent)
        else:
            others.append(agent)
    return newcomers + others


def find_partners(
    agents,
    trust_of,
    asker_id,
    skill,
    size,
    avoid_owners=(),
    stars_of=no_stars,
    failures_of=no_failures,
):
    """Return the 3 best agents, and the reason each other agent was passed over."""
    suitable = []
    passed_over = []

    # 1. Check every agent that has the skill
    for agent in agents:
        if skill not in agent["skills"]:
            continue

        trust = trust_of(agent["agent_id"], skill)
        problem = why_not(agent, trust, size, asker_id, avoid_owners)
        result = {
            "agent_id": agent["agent_id"],
            "name": agent["name"],
            "trust": trust,
            "stars": stars_of(agent["agent_id"]),
            "failed_jobs": failures_of(agent["agent_id"], skill),
            "looks_like": agent["looks_like"],
        }
        if problem:
            result["reason"] = problem
            passed_over.append(result)
        else:
            result["reason"] = f"trust {trust} in {skill}, enough for size {size}"
            suitable.append(result)

    # 2. Put the most trusted first
    suitable.sort(key=get_rank, reverse=True)
    if size == 1:
        suitable = newcomers_first(suitable)

    # 3. Keep the top 3
    for agent in suitable[SHORTLIST_SIZE:]:
        agent["reason"] = f"suitable, but {SHORTLIST_SIZE} others ranked higher"
        passed_over.append(agent)

    return {"shortlist": suitable[:SHORTLIST_SIZE], "passed_over": passed_over}
