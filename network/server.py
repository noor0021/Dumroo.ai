"""The network's web address. Agents send their requests here."""

import secrets

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse

from network.control import Control, EventLog, NotNow
from network.discovery import find_partners
from network.hiring import Hiring, check_size
from network.identity import IdentityError, Keys
from network.jobs import Jobs
from network.judge import Judge
from network.receipts import Receipts
from network.registry import NotAllowed, Registry
from network.reputation import Reputation
from network.reviews import Reviews
from network.state import build_state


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


def create_app(registry=None, network_keys=None, token=None, show_diary=False):
    """Put all the parts together. network_keys sign receipts, token is for control."""
    if registry is None:
        registry = Registry("receipts.db")
    if network_keys is None:
        network_keys = Keys(prefix="network")
    if token is None:
        token = secrets.token_hex(32)  # nobody knows it, so nobody can press a button
    diary = EventLog(registry.db, show=show_diary)
    jobs = Jobs(registry.db)
    receipts = Receipts(registry.db, network_keys, registry.clock)
    reputation = Reputation(registry, jobs, receipts, diary)
    hiring = Hiring(registry, jobs, diary, reputation.trust_of)
    judge = Judge(jobs, hiring, reputation, diary)
    reviews = Reviews(registry, jobs, receipts, reputation, diary, registry.clock)
    control = Control(registry, diary, token)
    app = FastAPI(title="Receipts")

    def let_in(message, action, permission=None):
        """Every signed request passes here first. Returns the sender."""
        control.check_not_stopped()
        agent = registry.authenticate(message, action, permission)
        control.check_not_paused(agent)
        return agent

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

    # 503 = not now, because a human stopped the network or paused this agent
    @app.exception_handler(NotNow)
    async def not_now(request, error):
        return JSONResponse({"refused": str(error)}, status_code=503)

    # ---- agents ------------------------------------------------------------

    @app.post("/agents")
    async def register(message: dict):
        control.check_not_stopped()
        sender = message.get("agent_id")
        if isinstance(sender, str) and registry.get(sender):
            control.check_not_paused(registry.get(sender))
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
        return let_in(message, "hello")

    @app.post("/discover")
    async def discover(message: dict):
        asker = let_in(message, "discover", permission="hire")
        skill, size, avoid_owners = read_search(message["body"])

        found = find_partners(
            registry.all(),
            reputation.trust_of,
            asker["agent_id"],
            skill,
            size,
            avoid_owners,
            reviews.stars_of,
            reputation.failures_of,
        )
        diary.record(
            asker["agent_id"], "discover", {"skill": skill, "size": size, "found": found}
        )
        return found

    # ---- jobs --------------------------------------------------------------

    @app.post("/jobs/hire")
    async def hire(message: dict):
        asker = let_in(message, "hire", permission="hire")
        return jobs.public_view(hiring.hire(asker, message["body"]))

    @app.post("/jobs/mine")
    async def my_jobs(message: dict):
        agent = let_in(message, "mine", permission="work")
        views = []
        for job in jobs.of_worker(agent["agent_id"]):
            views.append(jobs.worker_view(job))
        return views

    @app.post("/jobs/accept")
    async def accept(message: dict):
        agent = let_in(message, "accept", permission="work")
        return jobs.public_view(hiring.accept(agent, message["body"]))

    @app.post("/jobs/hand-back")
    async def hand_back(message: dict):
        agent = let_in(message, "hand-back", permission="work")
        return jobs.public_view(hiring.hand_back(agent, message["body"]))

    @app.post("/jobs/deliver")
    async def deliver(message: dict):
        agent = let_in(message, "deliver", permission="work")
        return jobs.public_view(judge.deliver(agent, message["body"]))

    @app.get("/jobs/{job_id}")
    async def show_job(job_id: str):
        job = jobs.get(job_id)
        if job is None:
            raise HTTPException(404, "no such job")
        return jobs.public_view(job)

    @app.post("/reviews")
    async def review(message: dict):
        agent = let_in(message, "review")
        return reviews.add(agent, message["body"])

    @app.get("/receipts/{job_id}")
    async def show_receipts(job_id: str):
        return receipts.of_job(job_id)

    # ---- for humans -----------------------------------------------------

    @app.get("/state")
    async def show_state():
        return build_state(registry, jobs, receipts, reputation, reviews, diary, control)

    @app.post("/control")
    async def press_button(body: dict):
        return control.press(body)

    @app.get("/log")
    async def show_log():
        return diary.all()

    return app
