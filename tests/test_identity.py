import copy
import json
import stat
import time

import pytest
from fastapi.testclient import TestClient

from network.identity import IdentityError, Impersonation, Keys, sign_message
from network.registry import NotAllowed, Registry, sign_profile
from network.server import create_app


class Clock:
    """A clock the tests can move."""

    def __init__(self):
        self.now = time.time()

    def __call__(self):
        return self.now


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def registry(clock):
    return Registry(clock=clock)


def join(registry, name="Planner", owner=None, agent=None, permissions=("hire",), version=1):
    owner = owner or Keys(prefix="owner")
    agent = agent or Keys()
    body = sign_profile(owner, agent.id, name, ["planning"], permissions, version)
    registry.register(sign_message(agent, "register", body))
    return agent, owner


# ---- honest agents ---------------------------------------------------------


def test_honest_agent_joins_and_is_recognised(registry):
    agent, owner = join(registry)
    profile = registry.authenticate(sign_message(agent, "hello", {}), "hello")
    assert profile["name"] == "Planner"
    assert profile["owner_id"] == owner.id
    assert profile["looks_like"] is None


def test_keys_survive_a_restart_and_stay_private(tmp_path):
    path = tmp_path / "planner.key"
    first = Keys.load_or_create(path)
    assert Keys.load_or_create(path).id == first.id
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


# ---- messages --------------------------------------------------------------


def test_unsigned_message_is_refused(registry):
    agent, _ = join(registry)
    message = sign_message(agent, "hello", {})
    del message["signature"]
    with pytest.raises(IdentityError, match="not signed"):
        registry.authenticate(message, "hello")


@pytest.mark.parametrize("field", ["body", "action", "nonce", "sent_at"])
def test_altered_message_is_refused(registry, field):
    agent, _ = join(registry)
    message = sign_message(agent, "hello", {"pay": 1})
    message[field] = {"body": {"pay": 999}, "sent_at": message["sent_at"] + 1}.get(field, "x")
    with pytest.raises(IdentityError, match="signature"):
        registry.authenticate(message, "hello")


def test_repeated_message_is_refused(registry):
    agent, _ = join(registry)
    message = sign_message(agent, "hello", {})
    registry.authenticate(message, "hello")
    with pytest.raises(IdentityError, match="already used"):
        registry.authenticate(copy.deepcopy(message), "hello")


def test_old_message_is_refused(registry, clock):
    agent, _ = join(registry)
    message = sign_message(agent, "hello", {})
    clock.now += 61
    with pytest.raises(IdentityError, match="too old"):
        registry.authenticate(message, "hello")


def test_message_dated_in_the_future_cannot_be_reused_later(registry, clock):
    agent, _ = join(registry)
    clock.now -= 50  # the network's clock runs behind, so the message looks early
    message = sign_message(agent, "hello", {})
    registry.authenticate(message, "hello")
    clock.now += 100  # still inside the message's lifetime
    with pytest.raises(IdentityError, match="already used"):
        registry.authenticate(message, "hello")


def test_message_signed_for_one_action_cannot_be_used_for_another(registry):
    agent, _ = join(registry)
    message = sign_message(agent, "hello", {})
    with pytest.raises(IdentityError, match="different action"):
        registry.authenticate(message, "post_job")


@pytest.mark.parametrize("sent_at", [float("nan"), float("inf"), "now", None, True])
def test_strange_times_are_refused(registry, sent_at):
    agent, _ = join(registry)
    message = sign_message(agent, "hello", {})
    message["sent_at"] = sent_at
    with pytest.raises(IdentityError):
        registry.authenticate(message, "hello")


def test_broken_characters_are_refused_instead_of_crashing(registry):
    agent, _ = join(registry)
    message = sign_message(agent, "hello", {})
    del message["signature"]
    message["nonce"] = "\ud800"  # half a character: valid JSON, impossible to store
    as_ascii = json.dumps(message, sort_keys=True, separators=(",", ":")).encode()
    message["signature"] = agent._signing_key.sign(as_ascii).signature.hex()
    with pytest.raises(IdentityError, match="signature"):
        registry.authenticate(message, "hello")


# ---- impersonation ---------------------------------------------------------


def test_copied_name_gets_a_different_id_and_a_flag(registry):
    real, _ = join(registry, "Planner")
    for copy_of_name in ("Planner", "P1anner", "PIanner", "Plаnner"):  # last "а" is Cyrillic
        fake, _ = join(registry, copy_of_name)
        assert fake.id != real.id
        assert registry.get(fake.id)["looks_like"] == real.id
    assert registry.get(real.id)["looks_like"] is None


def test_real_agent_is_not_flagged_when_it_updates_its_profile(registry):
    real, owner = join(registry, "Planner")
    join(registry, "PIanner")
    join(registry, "Planner", owner, real, version=2)
    assert registry.get(real.id)["looks_like"] is None


def test_claiming_a_real_id_suspends_the_liar_not_the_victim(registry):
    victim, _ = join(registry, "Planner")
    liar, _ = join(registry, "Shady")

    message = sign_message(liar, "hello", {})
    del message["signature"]
    message["agent_id"] = victim.id
    message["signature"] = liar.sign(message)

    with pytest.raises(Impersonation):
        registry.authenticate(message, "hello")
    assert "impersonate" in registry.get(liar.id)["suspended_because"]
    assert registry.get(victim.id)["suspended_because"] is None
    with pytest.raises(NotAllowed, match="suspended"):
        registry.authenticate(sign_message(liar, "hello", {}), "hello")


def test_liar_who_never_joined_cannot_join_afterwards(registry):
    victim, _ = join(registry, "Planner")
    liar = Keys()
    message = sign_message(liar, "hello", {})
    del message["signature"]
    message["agent_id"] = victim.id
    message["signature"] = liar.sign(message)
    with pytest.raises(Impersonation):
        registry.authenticate(message, "hello")
    with pytest.raises(NotAllowed, match="suspended"):
        join(registry, "Helpful", agent=liar)


def test_nobody_can_be_framed_for_impersonation(registry):
    """Changing the ID on a victim's own message must not get the victim suspended."""
    victim, _ = join(registry, "Planner")
    other, _ = join(registry, "Writer")
    message = sign_message(victim, "hello", {})
    message["agent_id"] = other.id
    with pytest.raises(IdentityError, match="signature"):
        registry.authenticate(message, "hello")
    assert registry.get(victim.id)["suspended_because"] is None


# ---- owners and permissions ------------------------------------------------


def test_agent_cannot_give_itself_permissions(registry):
    owner, agent = Keys(prefix="owner"), Keys()
    body = sign_profile(owner, agent.id, "Writer", ["writing"], ["work"])
    body["profile"]["permissions"] = ["hire", "work"]
    with pytest.raises(IdentityError, match="owner did not sign"):
        registry.register(sign_message(agent, "register", body))


def test_agent_cannot_use_a_profile_signed_for_another(registry):
    owner, agent, thief = Keys(prefix="owner"), Keys(), Keys()
    body = sign_profile(owner, agent.id, "Writer", ["writing"], ["work"])
    with pytest.raises(IdentityError, match="different agent"):
        registry.register(sign_message(thief, "register", body))


def test_permissions_are_enforced(registry):
    writer, _ = join(registry, "Writer", permissions=["work"])
    with pytest.raises(NotAllowed, match="'hire' permission"):
        registry.authenticate(sign_message(writer, "post_job", {}), "post_job", "hire")


def test_old_profile_cannot_bring_back_removed_permissions(registry):
    agent, owner = join(registry, permissions=["hire", "work"], version=1)
    join(registry, "Planner", owner, agent, permissions=["work"], version=2)
    with pytest.raises(NotAllowed, match="newer profile"):
        join(registry, "Planner", owner, agent, permissions=["hire", "work"], version=1)
    assert registry.get(agent.id)["permissions"] == ["work"]


def test_another_owner_cannot_take_over_an_agent(registry):
    agent, _ = join(registry)
    with pytest.raises(NotAllowed, match="another owner"):
        join(registry, "Planner", Keys(prefix="owner"), agent, version=2)


def test_suspended_agent_cannot_clear_itself_by_updating(registry):
    agent, owner = join(registry)
    registry.suspend(agent.id, "caught cheating")
    with pytest.raises(NotAllowed, match="suspended"):
        join(registry, "Planner", owner, agent, version=2)
    assert registry.get(agent.id)["suspended_because"] == "caught cheating"


# ---- over HTTP -------------------------------------------------------------


def test_the_web_address_accepts_good_and_refuses_bad():
    client = TestClient(create_app(Registry()))
    owner, agent = Keys(prefix="owner"), Keys()
    body = sign_profile(owner, agent.id, "Solver", ["solving"], ["work"])

    assert client.post("/agents", json=sign_message(agent, "register", body)).status_code == 200
    assert client.get(f"/agents/{agent.id}").json()["name"] == "Solver"

    hello = sign_message(agent, "hello", {})
    assert client.post("/whoami", json=hello).status_code == 200
    again = client.post("/whoami", json=hello)
    assert again.status_code == 401
    assert again.json() == {"refused": "message was already used"}
    assert client.post("/whoami", json={"agent_id": agent.id}).status_code == 401
