"""An agent's profile: its name, skills and permissions, signed by its owner."""

import re
import unicodedata

from network.identity import IdentityError, signature_ok

PERMISSIONS = {"hire", "work"}

PROFILE_FIELDS = {
    "agent_id",
    "name",
    "owner_public_key",
    "skills",
    "permissions",
    "version",
}

# Characters often swapped in to fake a name: digits and "i", then Cyrillic letters.
LOOKALIKES = str.maketrans("0135i" + "аеорсхі", "olesl" + "aeopcxl")


class NotAllowed(Exception):
    """We know who is asking, but the answer is no. The text says why."""


def name_shape(name):
    """Reduce a name to its basic shape, so "P1anner" and "planner" match."""
    plain = unicodedata.normalize("NFKC", name)
    plain = plain.casefold()
    plain = plain.translate(LOOKALIKES)
    return re.sub(r"[\W_]", "", plain)  # drop spaces and symbols


def sign_profile(owner_keys, agent_id, name, skills, permissions, version=1):
    """Done by the owner: describe an agent and sign the description."""
    profile = {
        "agent_id": agent_id,
        "name": name,
        "owner_public_key": owner_keys.public_key,
        "skills": sorted(skills),
        "permissions": sorted(permissions),
        "version": version,
    }
    return {"profile": profile, "owner_signature": owner_keys.sign(profile)}


def check_profile(body, sender_id):
    """Return the profile if the owner signed it and every field is sensible."""
    if not isinstance(body, dict) or set(body) != {"profile", "owner_signature"}:
        raise IdentityError("registration needs a profile and the owner's signature")

    profile = body["profile"]
    if not isinstance(profile, dict) or set(profile) != PROFILE_FIELDS:
        raise IdentityError("profile has missing or extra fields")
    if not signature_ok(profile, body["owner_signature"], profile["owner_public_key"]):
        raise IdentityError("the owner did not sign this profile")
    if profile["agent_id"] != sender_id:
        raise IdentityError("this profile was signed for a different agent")

    check_name(profile["name"])
    check_version(profile["version"])
    check_words("skills", profile["skills"])
    check_words("permissions", profile["permissions"])

    unknown = set(profile["permissions"]) - PERMISSIONS
    if unknown:
        raise NotAllowed("unknown permissions: " + ", ".join(sorted(unknown)))
    return profile


def check_name(name):
    problem = "name must be 1 to 40 characters, with a letter or number"
    if not isinstance(name, str):
        raise NotAllowed(problem)
    if len(name) < 1 or len(name) > 40:
        raise NotAllowed(problem)
    if name_shape(name) == "":
        raise NotAllowed(problem)


def check_version(version):
    if type(version) is not int or version < 1 or version > 1_000_000:
        raise NotAllowed("version must be a whole number from 1")


def check_words(field, values):
    problem = f"{field} must be a list of words"
    if not isinstance(values, list):
        raise NotAllowed(problem)
    for value in values:
        if not isinstance(value, str):
            raise NotAllowed(problem)
