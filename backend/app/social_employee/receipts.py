"""Hash-chained receipts: proposed -> authorized -> executed, per owner."""

from __future__ import annotations

import hashlib
import json

from .models import Receipt

GENESIS = "0" * 64


def receipt_hash(receipt: Receipt) -> str:
    body = receipt.model_dump(exclude={"hash"})
    encoded = json.dumps(body, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def seal(receipt: Receipt) -> Receipt:
    receipt.hash = receipt_hash(receipt)
    return receipt


def verify_chain(receipts: list[Receipt]) -> bool:
    """True when every receipt hashes correctly and links to the one before it."""
    prev = GENESIS
    for receipt in receipts:
        if receipt.prev_hash != prev or receipt.hash != receipt_hash(receipt):
            return False
        prev = receipt.hash
    return True
