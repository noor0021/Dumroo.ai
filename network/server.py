"""The network's web address. Agents talk to it over HTTP.

It holds no private keys. It only checks signatures.
"""

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

from network.identity import IdentityError
from network.registry import NotAllowed, Registry


def create_app(registry=None):
    app = FastAPI(title="Receipts")
    registry = registry or Registry("receipts.db")

    @app.exception_handler(IdentityError)
    async def not_who_you_say(request: Request, error: IdentityError):
        return JSONResponse({"refused": str(error)}, status_code=401)

    @app.exception_handler(NotAllowed)
    async def not_allowed(request: Request, error: NotAllowed):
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
        """A signed hello. Agents use it to check that their key works."""
        return registry.authenticate(message, "hello")

    return app
