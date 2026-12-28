"""Everything a person may see about the network, in one picture."""

from network.trust import get_score


def build_state(registry, jobs, receipts, reputation, reviews, diary, control):
    agents = []
    for agent in registry.all():
        agents.append(show_agent(agent, reputation, reviews))

    job_views = []
    for job in jobs.all():
        job_views.append(jobs.public_view(job))  # hides work that is not checked yet

    return {
        "stopped": control.is_stopped(),
        "agents": agents,
        "jobs": job_views,
        "receipts": receipts.all(),
        "reviews": reviews.all(),
        "log": diary.all(),
        "network_public_key": receipts.keys.public_key,
    }


def show_agent(agent, reputation, reviews):
    """One agent with its trust and score for each skill."""
    skills = []
    for skill in agent["skills"]:
        trust = reputation.trust_of(agent["agent_id"], skill)
        score = get_score(trust, agent["suspended_because"])
        skills.append({"skill": skill, "trust": trust, "score": score})

    status = "active"
    if agent["paused"]:
        status = "paused"
    if agent["suspended_because"]:
        status = "suspended"
    return {
        "agent_id": agent["agent_id"],
        "name": agent["name"],
        "owner_id": agent["owner_id"],
        "permissions": agent["permissions"],
        "looks_like": agent["looks_like"],
        "status": status,
        "suspended_because": agent["suspended_because"],
        "skills": skills,
        "stars": reviews.stars_of(agent["agent_id"]),
    }
