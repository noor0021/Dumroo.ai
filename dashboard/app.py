"""The dashboard: watch the agents, run the attacks and press stop.

It is its own small program. It talks to the network only through /state and /control.
"""

import secrets
import threading
import webbrowser
from pathlib import Path

import httpx
import uvicorn
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

import demos.stage
from dashboard.show import COMMANDS, NETWORK, Show

FOLDER = Path(__file__).parent
PORT = 8080
MOST_SHOWN = 40  # the ring attack makes hundreds of jobs


def make_small(state):
    """Only what the page draws, so asking twice a second stays fast."""
    if state is None:
        return None
    past = {}  # agent -> points from made-up history, which is its trust at the start
    receipts = []
    for receipt in state["receipts"]:
        if receipt["customer"] == "made-up history":
            past[receipt["agent"]] = past.get(receipt["agent"], 0) + receipt["points"]
        else:
            receipts.append(receipt)
    return {
        "stopped": state["stopped"],
        "agents": state["agents"],
        "past": past,
        "jobs": state["jobs"][-MOST_SHOWN:],
        "receipts": receipts[-MOST_SHOWN:],
        "receipt_count": len(receipts),
    }


def create_app(show, page_token):
    app = FastAPI(title="Receipts dashboard")
    # Another website must not be able to press our buttons through the browser
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])

    def check_page(token):
        if not secrets.compare_digest(token.encode(), page_token.encode()):
            raise HTTPException(403, "reload the page")

    @app.get("/")
    def page():
        html = (FOLDER / "page.html").read_text(encoding="utf-8")
        return HTMLResponse(html.replace("PAGE_TOKEN", page_token))

    @app.get("/style.css")
    def style():
        return FileResponse(FOLDER / "style.css")

    @app.get("/page.js")
    def script():
        return FileResponse(FOLDER / "page.js")

    @app.get("/now")
    def now():
        running = show.is_running()  # before the state, so the last state is never missed
        return {
            "name": show.name,
            "number": show.number,
            "running": running,
            "state": make_small(show.read_state()),
            "lines": list(show.lines),
        }

    @app.post("/run/{name}")
    def run_one(name: str, x_page_token: str = Header("")):
        check_page(x_page_token)
        if name not in COMMANDS:
            raise HTTPException(404, "no such demo")
        show.start(name)
        return {"started": name}

    @app.post("/press")
    def press(button: dict, x_page_token: str = Header("")):
        """Pass a stop, start, pause or resume on to the network, with its secret token."""
        check_page(x_page_token)
        body = {"action": button.get("action"), "agent_id": button.get("agent_id")}
        try:
            body["token"] = (demos.stage.KEYS_FOLDER / "control.token").read_text()
            answer = httpx.post(NETWORK + "/control", json=body, timeout=10)
        except (httpx.HTTPError, FileNotFoundError):
            raise HTTPException(409, "nothing is running") from None
        return answer.json()

    return app


def run():
    """Open the dashboard in the browser, with every demo and attack as a button"""
    show = Show()
    url = f"http://127.0.0.1:{PORT}"
    print(f"The dashboard is at {url} (Ctrl-C to close)")
    threading.Timer(1, webbrowser.open, [url]).start()
    try:
        uvicorn.run(
            create_app(show, secrets.token_hex(16)),
            host="127.0.0.1",
            port=PORT,
            log_level="warning",
        )
    finally:
        show.close()
