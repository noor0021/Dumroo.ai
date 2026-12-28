"""How an agent talks to the network: every request is signed with its own key."""

import json
import time
from pathlib import Path

import httpx

from network.identity import Keys, sign_message


HTTP = httpx.Client(timeout=10)  # one shared connection is much faster than many


class Refused(Exception):
    """The network said no. The text says why."""


class Connection:
    def __init__(self, folder, url):
        """folder holds this agent's private key and its owner-signed profile."""
        self.keys = Keys.load_or_create(Path(folder) / "agent.key")
        self.profile = json.loads((Path(folder) / "profile.json").read_text())
        self.name = self.profile["profile"]["name"]
        self.url = url
        self.waiting = False

    def join(self):
        return self.send("/agents", "register", self.profile)

    def send(self, path, action, body):
        """Sign a request, send it and return the answer.

        503 means a human stopped the network or paused me. Then wait and try again.
        """
        while True:
            message = sign_message(self.keys, action, body)
            answer = HTTP.post(self.url + path, json=message)
            if answer.status_code != 503:
                self.waiting = False
                return read_answer(answer)
            if not self.waiting:
                self.say(f"{answer.json()['refused']}, so I wait")
                self.waiting = True
            time.sleep(0.3)

    def get(self, path):
        """Public pages need no signature."""
        return read_answer(HTTP.get(self.url + path))

    def say(self, text):
        print(f"[{self.name}]", text, flush=True)

    # ---- hiring someone ----------------------------------------------------

    def find_partner(self, skill, size, avoid_owners):
        """Ask the network who fits, show every reason, and pick the first one."""
        body = {"skill": skill, "size": size, "avoid_owners": avoid_owners}
        found = self.send("/discover", "discover", body)
        self.say(f"I need someone for {skill}, size {size}")
        for agent in found["shortlist"]:
            self.say(f"  YES {agent['name']}: {agent['reason']}")
        for agent in found["passed_over"]:
            self.say(f"  NO  {agent['name']}: {agent['reason']}")
        if not found["shortlist"]:
            return None
        return found["shortlist"][0]

    def hire(self, worker, skill, brief, **details):
        """Offer a job. details can hold size, parent_job or checks."""
        body = {"skill": skill, "worker_id": worker["agent_id"], "brief": brief}
        body.update(details)
        return self.send("/jobs/hire", "hire", body)

    def wait_for(self, job, seconds=120):
        """Wait until the hired agent has delivered or handed back."""
        give_up_at = time.time() + seconds
        while time.time() < give_up_at:
            job = self.get("/jobs/" + job["job_id"])
            if job["state"] not in ("offered", "accepted"):
                return job
            time.sleep(0.1)
        return job


def read_answer(answer):
    if answer.status_code == 200:
        return answer.json()
    try:
        reason = answer.json().get("refused", "no reason given")
    except ValueError:
        reason = "no reason given"
    raise Refused(f"{reason} ({answer.status_code})")
