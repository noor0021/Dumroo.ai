"""The school: a customer that orders a worksheet and prints it."""

from network.jobs import PLAN


def order_worksheet(connection, brief, size):
    """Find a Planner, hire it and wait. Returns the Planner's job, or None."""
    planner = connection.find_partner(PLAN, size, [])
    if planner is None:
        connection.say("I found no Planner")
        return None
    connection.say(f"I hire {planner['name']}: {brief}")
    job = connection.hire(planner, PLAN, brief, size=size)
    return connection.wait_for(job, seconds=600)


def get_questions(connection, job):
    """The finished worksheet as a list, or None if the job was not finished."""
    if job is None or job["result"] != "passed":
        return None
    write_job = connection.get("/jobs/" + job["work"]["write_job"])
    return write_job["work"]


def print_worksheet(questions):
    print("\n---- The worksheet ----")
    for number in range(len(questions)):
        item = questions[number]
        print(f"{number + 1}. {item['question']}")
        print(f"   sum: {item['sum']}   answer: {item['answer']}")


def leave_review(connection, job):
    """Give the Planner 5 stars, using the receipt of this job as proof."""
    for receipt in connection.get("/state")["receipts"]:
        if receipt["job"] == job["job_id"]:
            body = {"about": job["worker_id"], "stars": 5, "receipt_id": receipt["receipt_id"]}
            connection.send("/reviews", "review", body)
            connection.say("I gave the Planner 5 stars, with my receipt as proof")
