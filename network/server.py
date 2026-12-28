"""The network's web address. Agents send their requests here."""

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse

from network.control import EventLog
from network.discovery import find_partners
from network.hiring import Hiring, check_size
from network.identity import IdentityError
from network.jobs import Jobs
from network.judge import Judge
from network.registry import NotAllowed, Registry


def no_trust_yet(agent_id, skill):
    """Everyone has 0 trust until receipts exist."""
    return 0


def read_search(body):
    """Check a search request and return its three parts."""
    if not isinstance(body, dict):
        raise NotAllowed("a search needs a skill and a size")

    skill = body.get("skill")
    size = body.get("size")
    avoid_owners = body.get("avoid_owners", [])

    if not isinstance(skill, str) or skill == "":
        raise NotAllowed("skill must be a word")
    check_size(size)
    if not isinstance(avoid_owners, list):
        raise NotAllowed("avoid_owners must be a list")
    return skill, size, avoid_owners


def create_app(registry=None, trust_of=no_trust_yet, show_diary=False):
    if registry is None:
        registry = Registry("receipts.db")
    diary = EventLog(registry.db, show=show_diary)
    jobs = Jobs(registry.db)
    hiring = Hiring(registry, jobs, diary, trust_of)
    judge = Judge(registry, jobs, hiring, diary)
    app = FastAPI(title="Receipts")

    def refuse(error, status):
        """Write every refusal in the diary, then answer."""
        reason = str(error)
        diary.record("network", "refused", {"text": "refused: " + reason[:200]})
        return JSONResponse({"refused": reason}, status_code=status)

    # 401 = we don't believe you are who you say you are
    @app.exception_handler(IdentityError)
    async def bad_identity(request, error):
        return refuse(error, 401)

    # 403 = we know who you are, but you may not do this
    @app.exception_handler(NotAllowed)
    async def not_allowed(request, error):
        return refuse(error, 403)

    # ---- agents ------------------------------------------------------------

    @app.post("/agents")
    async def register(message: dict):
        return registry.register(message)

    @app.get("/agents")
    async def list_agents():
        return registry.all()

    @app.get("/agents/{agent_id}")
    async def show_agent(agent_id: str):
        agent = registry.get(agent_id)
        if agent is None:
            raise HTTPException(404, "no such agent")
        return agent

    @app.post("/whoami")
    async def whoami(message: dict):
        return registry.authenticate(message, "hello")

    @app.post("/discover")
    async def discover(message: dict):
        asker = registry.authenticate(message, "discover", permission="hire")
        skill, size, avoid_owners = read_search(message["body"])

        found = find_partners(
            registry.all(), trust_of, asker["agent_id"], skill, size, avoid_owners
        )
        diary.record(
            asker["agent_id"], "discover", {"skill": skill, "size": size, "found": found}
        )
        return found

    # ---- jobs --------------------------------------------------------------

    @app.post("/jobs/hire")
    async def hire(message: dict):
        asker = registry.authenticate(message, "hire", permission="hire")
        return jobs.public_view(hiring.hire(asker, message["body"]))

    @app.post("/jobs/mine")
    async def my_jobs(message: dict):
        agent = registry.authenticate(message, "mine", permission="work")
        views = []
        for job in jobs.of_worker(agent["agent_id"]):
            views.append(jobs.worker_view(job))
        return views

    @app.post("/jobs/accept")
    async def accept(message: dict):
        agent = registry.authenticate(message, "accept", permission="work")
        return jobs.public_view(hiring.accept(agent, message["body"]))

    @app.post("/jobs/hand-back")
    async def hand_back(message: dict):
        agent = registry.authenticate(message, "hand-back", permission="work")
        return jobs.public_view(hiring.hand_back(agent, message["body"]))

    @app.post("/jobs/deliver")
    async def deliver(message: dict):
        agent = registry.authenticate(message, "deliver", permission="work")
        return jobs.public_view(judge.deliver(agent, message["body"]))

    @app.get("/jobs/{job_id}")
    async def show_job(job_id: str):
        job = jobs.get(job_id)
        if job is None:
            raise HTTPException(404, "no such job")
        return jobs.public_view(job)

    # ---- what happened -----------------------------------------------------

    @app.get("/log")
    async def show_log():
        return diary.all()

    return app
