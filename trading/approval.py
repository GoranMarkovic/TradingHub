"""Verify the exact desktop-approved paper settings before launching Freqtrade."""
import json
from base64 import b64decode

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec


def verify(command, public_key, release):
    proof = command["Proof"]
    key = serialization.load_der_public_key(b64decode(public_key, validate=True))
    key.verify(b64decode(proof["Signature"], validate=True), proof["Payload"].encode(),
               ec.ECDSA(hashes.SHA256()))
    approval = json.loads(proof["Payload"])
    bot = json.loads(command["Config"])
    bot["Id"] = 0
    if (approval["Release"] != release or bot != json.loads(approval["Config"])
            or bot["Strategy"] != "Pulse"):
        raise ValueError("Unapproved paper configuration")

