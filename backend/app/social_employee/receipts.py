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


def order_chain(receipts: list[Receipt]) -> list[Receipt]:
    """Order receipts by following prev_hash links from the genesis hash.

    Receipts that don't link into the chain are appended at the end, so a
    broken chain still shows every receipt and fails verify_chain.
    """
    by_prev = {r.prev_hash: r for r in receipts}
    ordered: list[Receipt] = []
    seen: set[str] = set()
    current = by_prev.get(GENESIS)
    while current is not None and current.id not in seen:
        ordered.append(current)
        seen.add(current.id)
        current = by_prev.get(current.hash)
    ordered.extend(r for r in sorted(receipts, key=lambda r: r.created_at) if r.id not in seen)
    return ordered
