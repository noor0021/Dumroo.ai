"""The network's web address. Agents send their requests here."""

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse

from network.control import EventLog
from network.discovery import find_partners
from network.identity import IdentityError
from network.registry import NotAllowed, Registry


def no_trust_yet(agent_id, skill):
    """Everyone has 0 trust until step 4 adds receipts."""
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
    if type(size) is not int or size < 1 or size > 100:
        raise NotAllowed("size must be a whole number from 1 to 100")
    if not isinstance(avoid_owners, list):
        raise NotAllowed("avoid_owners must be a list")
    return skill, size, avoid_owners


def create_app(registry=None, trust_of=no_trust_yet):
    if registry is None:
        registry = Registry("receipts.db")
    diary = EventLog(registry.db)
    app = FastAPI(title="Receipts")

    # 401 = we don't believe you are who you say you are
    @app.exception_handler(IdentityError)
    async def bad_identity(request, error):
        return JSONResponse({"refused": str(error)}, status_code=401)

    # 403 = we know who you are, but you may not do this
    @app.exception_handler(NotAllowed)
    async def not_allowed(request, error):
        return JSONResponse({"refused": str(error)}, status_code=403)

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

    @app.get("/log")
    async def show_log():
        return diary.all()

    return app
