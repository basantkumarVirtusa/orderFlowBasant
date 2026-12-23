"""Structural architecture tests for NFR-01, NFR-02, NFR-04 and NFR-08."""
import ast
import dataclasses
from pathlib import Path

from domain.models import OrderState
from domain.shipping_policy import PLACEHOLDER_RATE_TABLE
from domain.state_machine import ALLOWED_TRANSITIONS, SHIPPED_OR_LATER
from repositories.append_only_log import AppendOnlyLog, ShippingLabelEntry

SRC = Path(__file__).resolve().parents[2] / "src"
MONEY_AND_SHIPPING_FILES = [
    SRC / "domain" / "money.py",
    SRC / "domain" / "shipping_policy.py",
    SRC / "domain" / "pick_policy.py",
    SRC / "services" / "pack_service.py",
    SRC / "repositories" / "append_only_log.py",
]


def _tree(path: Path) -> ast.AST:
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


def _isinstance_guard_names(tree: ast.AST) -> set[int]:
    """Ids of Name nodes used only as the type argument of isinstance (rejection guards)."""
    guarded = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "isinstance":
            guarded.update(id(arg) for arg in node.args[1:] if isinstance(arg, ast.Name))
    return guarded


def test_nfr01_ac07_no_float_or_double_in_money_or_shipping_code():
    violations = []
    for path in MONEY_AND_SHIPPING_FILES:
        tree = _tree(path)
        guarded = _isinstance_guard_names(tree)
        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and node.id in {"float", "double"}:
                if id(node) not in guarded:
                    violations.append(f"{path.name}:{node.lineno} uses {node.id}")
            if isinstance(node, ast.Constant) and isinstance(node.value, float):
                violations.append(f"{path.name}:{node.lineno} float literal")
            if isinstance(node, ast.Attribute) and node.attr in {"float64", "float32", "double"}:
                violations.append(f"{path.name}:{node.lineno} uses {node.attr}")
    assert violations == []


def test_nfr01_ac07_shipping_rates_are_decimal():
    table = PLACEHOLDER_RATE_TABLE
    assert all(isinstance(v, type(table.zone_base_fee["ZONE-A"])) for v in table.zone_base_fee.values())
    assert all(type(t.surcharge).__name__ == "Decimal" for t in table.weight_tiers)


def test_nfr08_ac04_shipped_orders_cannot_be_mutated_by_transition_table():
    lifecycle = {
        OrderState.SHIPPED,
        OrderState.OUT_FOR_DELIVERY,
        OrderState.DELIVERED,
        OrderState.RETURN_INITIATED,
    }
    assert SHIPPED_OR_LATER == lifecycle
    for state in SHIPPED_OR_LATER:
        targets = ALLOWED_TRANSITIONS.get(state, frozenset())
        assert targets <= lifecycle, f"{state} may leave the shipped lifecycle"
        assert OrderState.CANCELLED not in targets


def test_nfr08_ac04_state_is_written_only_by_state_machine():
    violations = []
    for path in sorted(SRC.rglob("*.py")):
        if path == SRC / "domain" / "state_machine.py":
            continue
        for node in ast.walk(_tree(path)):
            targets = []
            if isinstance(node, ast.Assign):
                targets = node.targets
            elif isinstance(node, ast.AugAssign):
                targets = [node.target]
            for target in targets:
                if isinstance(target, ast.Attribute) and target.attr == "state":
                    violations.append(f"{path.relative_to(SRC)}:{node.lineno}")
    assert violations == []


def test_nfr08_ac05_inventory_on_hand_is_written_only_under_inventory_lock():
    path = SRC / "repositories" / "inventory_repository.py"
    tree = _tree(path)
    locked_ranges = []
    for node in ast.walk(tree):
        if isinstance(node, ast.With) and any(
            ast.unparse(item.context_expr) == "self._lock" for item in node.items
        ):
            locked_ranges.append((node.lineno, node.end_lineno))
        # Seeding happens in __init__, before the repository is shared between threads.
        if isinstance(node, ast.FunctionDef) and node.name == "__init__":
            locked_ranges.append((node.lineno, node.end_lineno))

    unguarded = []
    for node in ast.walk(tree):
        targets = []
        if isinstance(node, ast.Assign):
            targets = node.targets
        elif isinstance(node, ast.AugAssign):
            targets = [node.target]
        for target in targets:
            if "_on_hand" in ast.unparse(target) and not any(
                start <= node.lineno <= end for start, end in locked_ranges
            ):
                unguarded.append(node.lineno)
    assert unguarded == []


def test_nfr08_ac05_inventory_reserve_checks_stock_before_deducting():
    source = (SRC / "repositories" / "inventory_repository.py").read_text(encoding="utf-8")
    check = source.index("< quantity")
    deduct = source.index("self._on_hand[(warehouse_id, sku)] -= quantity")
    assert check < deduct


def test_nfr02_ac05_append_only_logs_expose_no_update_or_delete():
    public = {name for name in vars(AppendOnlyLog) if not name.startswith("_")}
    assert public == {"append", "entries"}


def test_nfr02_ac07_shipping_label_rows_are_immutable():
    assert dataclasses.fields(ShippingLabelEntry)
    assert ShippingLabelEntry.__dataclass_params__.frozen is True


def test_nfr04_ac06_warehouse_actions_call_the_boundary_check():
    for relative in ("services/pick_service.py", "services/pack_service.py"):
        tree = _tree(SRC / relative)
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name in {"pick", "pack"}:
                calls = {
                    getattr(c.func, "id", None) or getattr(c.func, "attr", None)
                    for c in ast.walk(node)
                    if isinstance(c, ast.Call)
                }
                assert "authorize_warehouse_action" in calls, f"{relative}:{node.name}"


SPRINT3_MONEY_FILES = [
    SRC / "domain" / "refund_policy.py",
    SRC / "services" / "cancellation.py",
    SRC / "services" / "admin_metrics.py",
]


def _calls_in_function(path: Path, function_name: str, class_name: str | None = None) -> set[str]:
    for node in ast.walk(_tree(path)):
        if isinstance(node, ast.FunctionDef) and node.name == function_name:
            return {
                getattr(c.func, "id", None) or getattr(c.func, "attr", None)
                for c in ast.walk(node)
                if isinstance(c, ast.Call)
            }
    raise AssertionError(f"{path.name} has no function {function_name}")


def test_nfr01_ac08_ac10_refund_and_metrics_code_has_no_float():
    violations = []
    for path in SPRINT3_MONEY_FILES:
        tree = _tree(path)
        guarded = _isinstance_guard_names(tree)
        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and node.id in {"float", "double"}:
                if id(node) not in guarded:
                    violations.append(f"{path.name}:{node.lineno} uses {node.id}")
            if isinstance(node, ast.Constant) and isinstance(node.value, float):
                violations.append(f"{path.name}:{node.lineno} float literal")
    assert violations == []


def test_nfr04_ac08_cancellation_calls_the_ownership_check():
    calls = _calls_in_function(SRC / "services" / "cancellation.py", "cancel_as")
    assert "authorize_cancellation" in calls


def test_nfr04_ac09_timeline_calls_the_view_boundary_check():
    calls = _calls_in_function(SRC / "services" / "timeline.py", "get")
    assert "authorize_order_view" in calls


def test_nfr04_ac10_metrics_calls_the_admin_boundary_check():
    calls = _calls_in_function(SRC / "services" / "admin_metrics.py", "snapshot")
    assert "authorize_admin" in calls


def test_nfr08_ac08_cancellable_states_stop_before_packed():
    from domain.state_machine import CANCELLABLE_STATES

    assert CANCELLABLE_STATES == frozenset(
        {OrderState.CREATED, OrderState.ON_HOLD, OrderState.CONFIRMED, OrderState.PICKED}
    )
    assert CANCELLABLE_STATES.isdisjoint({OrderState.PACKED} | set(SHIPPED_OR_LATER))
