"""The loop every hired agent runs: join, wait for a job, do it, deliver it."""

import os
import sys
import time

import httpx

from agents.client import Connection, Refused
from llm import LLMError


def run(do_job):
    """Start an agent program. do_job(connection, job) returns the work, or None."""
    folder, url = sys.argv[1], sys.argv[2]
    connection = Connection(folder, url)
    try:
        connection.join()
        while True:
            for job in connection.send("/jobs/mine", "mine", {}):
                if job["state"] == "offered":
                    handle(connection, job, do_job)
            time.sleep(0.2)
    except httpx.HTTPError:
        connection.say("the network is gone, so I am closing")
    except Refused as problem:
        connection.say(f"the network refused me: {problem}")


def handle(connection, job, do_job):
    """Accept one job, then deliver it or hand it back."""
    this_job = {"job_id": job["job_id"]}
    connection.send("/jobs/accept", "accept", this_job)

    # "demo slow" sets this, so a person has time to press stop in the middle
    time.sleep(float(os.environ.get("RECEIPTS_DELAY", "0")))

    work = None
    try:
        work = do_job(connection, job)
    except LLMError as problem:
        connection.say(f"my AI model failed: {problem}")

    if work is not None:
        try:
            delivery = {"job_id": job["job_id"], "work": work}
            connection.send("/jobs/deliver", "deliver", delivery)
            return
        except Refused as problem:
            connection.say(f"my delivery was refused: {problem}")

    connection.say("I am not sure, so I hand this job back")
    connection.send("/jobs/hand-back", "hand-back", this_job)
