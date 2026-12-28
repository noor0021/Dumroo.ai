"""The buttons for the terminal: python run.py stop | start | pause <agent> | resume <agent>"""

import sys

import httpx

import demos.stage

URL = "http://127.0.0.1:8000"


def press(action, name=None, url=URL):
    """Send one control request to the running network. Exits with a clear message."""
    token_file = demos.stage.KEYS_FOLDER / "control.token"
    try:
        body = {"action": action}
        if name:
            body["agent_id"] = find_agent_id(name, url)
        # The network writes this file when it starts
        body["token"] = token_file.read_text()
        answer = httpx.post(url + "/control", json=body, timeout=10)
    except (httpx.HTTPError, FileNotFoundError):
        sys.exit(f"No network is running at {url}. Start one first.")
    if answer.status_code != 200:
        sys.exit("The network refused: " + answer.json()["refused"])
    print(f"Done: {action} {name or ''}")


def find_agent_id(name, url):
    """Turn a name into an ID. Names can be copied, so two matches are not enough."""
    matches = []
    for agent in httpx.get(url + "/agents", timeout=10).json():
        if agent["agent_id"] == name:
            return name
        if agent["name"].lower() == name.lower():
            matches.append(agent["agent_id"])
    if not matches:
        sys.exit(f"No agent is called {name}")
    if len(matches) > 1:
        sys.exit(f"{len(matches)} agents are called {name}. Use an ID: " + ", ".join(matches))
    return matches[0]
