"""Order endpoints. Controllers resolve identity and delegate to services; they never touch repositories."""
from datetime import datetime, timezone

from domain.errors import InvalidRequestError
from domain.models import OrderState


def _iso_utc(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _require_dict(value, name: str) -> dict:
    if not isinstance(value, dict):
        raise InvalidRequestError(f"{name} must be a JSON object")
    return value


def create_order(container, actor_id: str | None, body: dict) -> tuple[int, dict]:
    actor = container.identity.resolve(actor_id)
    lines = body.get("lines")
    if not isinstance(lines, list):
        raise InvalidRequestError("lines must be a JSON array")
    ship_to = _require_dict(body.get("ship_to", {}), "ship_to")
    result = container.submission.submit_as(actor, lines, ship_to)
    return 201, {
        "order_id": result.order_id,
        "state": result.state.value,
        "warehouse_id": result.warehouse_id,
        "failures": list(result.failures),
    }


def pick_order(container, actor_id: str | None, order_id: str, body: dict) -> tuple[int, dict]:
    actor = container.identity.resolve(actor_id)
    collected_raw = body.get("collected")
    if not isinstance(collected_raw, list):
        raise InvalidRequestError("collected must be a JSON array")
    collected = []
    for item in collected_raw:
        if not isinstance(item, dict) or "sku" not in item or "quantity" not in item:
            raise InvalidRequestError("each collected item requires sku and quantity")
        collected.append((item["sku"], item["quantity"]))
    state = container.picker.pick(actor, order_id, collected)
    return 200, {"order_id": order_id, "state": state.value}


def pack_order(container, actor_id: str | None, order_id: str) -> tuple[int, dict]:
    actor = container.identity.resolve(actor_id)
    label = container.packer.pack(actor, order_id)
    return 200, {
        "order_id": order_id,
        "state": OrderState.PACKED.value,
        "tracking_id": label.tracking_id,
        "zone": label.zone,
        "weight_grams": label.weight_grams,
        "shipping_cost": str(label.shipping_cost),
    }


def cancel_order(container, actor_id: str | None, order_id: str) -> tuple[int, dict]:
    actor = container.identity.resolve(actor_id)
    result = container.canceller.cancel_as(actor, order_id)
    return 200, {
        "order_id": result.order_id,
        "state": result.state.value,
        "refund": {"amount": str(result.refund.amount), "currency": result.refund.currency},
    }


def get_timeline(container, actor_id: str | None, order_id: str) -> tuple[int, dict]:
    actor = container.identity.resolve(actor_id)
    timeline = container.timeline.get(actor, order_id)
    warehouse = None
    if timeline.warehouse is not None:
        warehouse = {"warehouse_id": timeline.warehouse.warehouse_id, "name": timeline.warehouse.name}
    return 200, {
        "order_id": timeline.order_id,
        "current_state": timeline.current_state.value,
        "warehouse": warehouse,
        "tracking_id": timeline.tracking_id,
        "events": [
            {
                "from_state": e.from_state.value if e.from_state else None,
                "to_state": e.to_state.value,
                "reason_code": e.reason_code,
                "occurred_at": _iso_utc(e.occurred_at),
            }
            for e in timeline.events
        ],
    }


def get_admin_metrics(container, actor_id: str | None) -> tuple[int, dict]:
    actor = container.identity.resolve(actor_id)
    snapshot = container.metrics.snapshot(actor)
    return 200, {
        "as_of": _iso_utc(snapshot["as_of"]),
        "sla_window_hours": snapshot["sla_window_hours"],
        "sla_breaches": snapshot["sla_breaches"],
        "warehouses": [
            {**row, "utilisation_pct": str(row["utilisation_pct"])} for row in snapshot["warehouses"]
        ],
        "daily_volume": snapshot["daily_volume"],
        "pick_pack_throughput": snapshot["pick_pack_throughput"],
    }
