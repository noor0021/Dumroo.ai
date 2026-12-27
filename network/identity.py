"""Who is talking? Keys, IDs and signed messages.

Every agent (and every owner) holds a key pair:
  - the private key stays in its own file and is used to sign
  - the public key is shared, and lets anyone check a signature

An ID is a fingerprint of the public key. Names can be copied, IDs cannot:
to use an ID you need the private key behind it.
"""

import hashlib
import json
import os
import secrets
import time
from pathlib import Path

from nacl.exceptions import BadSignatureError
from nacl.signing import SigningKey, VerifyKey

MESSAGE_FIELDS = {"agent_id", "public_key", "action", "body", "nonce", "sent_at"}


class IdentityError(Exception):
    """The message cannot be trusted. The text says why."""


class Impersonation(IdentityError):
    """Someone signed with their own key but claimed another agent's ID.

    The signature is valid, so we know for certain who signed it.
    """

    def __init__(self, signer_id, claimed_id):
        super().__init__(f"{signer_id} signed this but claimed to be {claimed_id}")
        self.signer_id = signer_id
        self.claimed_id = claimed_id


def make_id(public_key, prefix="agent"):
    """Turn a public key into a short, fixed ID."""
    return f"{prefix}_{hashlib.sha256(bytes.fromhex(public_key)).hexdigest()[:32]}"


def to_bytes(data):
    """Write data the same way every time, so signer and checker see equal bytes."""
    text = json.dumps(
        data, sort_keys=True, separators=(",", ":"), allow_nan=False, ensure_ascii=False
    )
    return text.encode()  # broken characters raise an error here, so they never get in


def signature_ok(data, signature, public_key):
    """True if the holder of public_key signed exactly this data."""
    try:
        key = VerifyKey(bytes.fromhex(public_key))
        key.verify(to_bytes(data), bytes.fromhex(signature))
        return True
    except (BadSignatureError, ValueError, TypeError, RecursionError):
        return False


class Keys:
    """One key pair. prefix is "agent" or "owner"."""

    def __init__(self, signing_key=None, prefix="agent"):
        self._signing_key = signing_key or SigningKey.generate()
        self.public_key = self._signing_key.verify_key.encode().hex()
        self.id = make_id(self.public_key, prefix)

    def sign(self, data):
        return self._signing_key.sign(to_bytes(data)).signature.hex()

    @classmethod
    def load_or_create(cls, path, prefix="agent"):
        """Read the private key from path, or make a new one there."""
        path = Path(path)
        if path.exists():
            return cls(SigningKey(bytes.fromhex(path.read_text().strip())), prefix)
        keys = cls(prefix=prefix)
        path.parent.mkdir(parents=True, exist_ok=True)
        # 0o600: only this user on this computer may read the file
        handle = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(handle, "w") as file:
            file.write(keys._signing_key.encode().hex())
        return keys


def sign_message(keys, action, body):
    """Wrap a request so the network can check who sent it."""
    message = {
        "agent_id": keys.id,
        "public_key": keys.public_key,
        "action": action,
        "body": body,
        "nonce": secrets.token_hex(16),  # a one-time number, so it can't be resent
        "sent_at": int(time.time()),
    }
    return {**message, "signature": keys.sign(message)}


def check_message(message):
    """Raise IdentityError unless the claimed sender really signed this message."""
    if not isinstance(message, dict) or "signature" not in message:
        raise IdentityError("message is not signed")

    signed_part = {key: value for key, value in message.items() if key != "signature"}
    if set(signed_part) != MESSAGE_FIELDS:
        raise IdentityError("message has missing or extra fields")
    if type(message["sent_at"]) is not int:
        raise IdentityError("sent_at must be a whole number")
    for field in ("agent_id", "public_key", "action", "nonce"):
        if not isinstance(message[field], str):
            raise IdentityError(f"{field} must be text")

    if not signature_ok(signed_part, message["signature"], message["public_key"]):
        raise IdentityError("signature does not match")

    signer_id = make_id(message["public_key"])
    if signer_id != message["agent_id"]:
        raise Impersonation(signer_id, message["agent_id"])
