"""NFR-06: structured JSON log events carrying correlation_id and order_id.

Callers pass only non-PII fields (ids, codes, amounts). Never pass address, phone or email (NFR-03).
"""
import json
import logging

logger = logging.getLogger("orderflow")


def log_event(event: str, correlation_id: str, order_id: str, **fields: object) -> None:
    payload = {"event": event, "correlation_id": correlation_id, "order_id": order_id, **fields}
    logger.info(json.dumps(payload, sort_keys=True, default=str))
