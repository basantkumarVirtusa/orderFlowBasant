"""Structural architecture tests (NFR-08): layered dependencies and guardrails."""
import ast
import re
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src"

# Each layer must not import from the layers listed against it.
FORBIDDEN_IMPORTS = {
    "domain": {"services", "repositories", "controllers"},
    "repositories": {"services", "controllers"},
    "services": {"controllers"},
    "controllers": {"repositories"},
}


def _python_files(layer):
    return sorted((SRC / layer).rglob("*.py"))


def _imported_top_level_modules(path):
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    modules = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            modules.add(node.module.split(".")[0])
    return modules


def test_layer_directories_exist():
    for layer in ("domain", "repositories", "services", "controllers"):
        assert (SRC / layer).is_dir(), f"missing layer directory: src/{layer}"


def test_layered_dependency_direction_is_respected():
    violations = []
    for layer, forbidden in FORBIDDEN_IMPORTS.items():
        for path in _python_files(layer):
            for module in _imported_top_level_modules(path) & forbidden:
                violations.append(f"{path.relative_to(SRC)} imports {module}")
    assert violations == []


def test_no_float_or_double_in_monetary_layers():
    pattern = re.compile(r"\bfloat\(|:\s*float\b|->\s*float\b|\bdouble\b")
    violations = []
    for layer in ("domain", "repositories", "services"):
        for path in _python_files(layer):
            for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if pattern.search(line):
                    violations.append(f"{path.relative_to(SRC)}:{lineno}")
    assert violations == []


def test_negative_inventory_only_mutated_by_inventory_repository():
    allowed = SRC / "repositories" / "inventory_repository.py"
    violations = []
    for path in sorted(SRC.rglob("*.py")):
        if path == allowed:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            targets = []
            if isinstance(node, ast.Assign):
                targets = node.targets
            elif isinstance(node, ast.AugAssign):
                targets = [node.target]
            for target in targets:
                if "on_hand" in ast.unparse(target):
                    violations.append(f"{path.relative_to(SRC)}:{node.lineno}")
    assert violations == []


def test_shipped_orders_cannot_be_mutated_outside_state_machine():
    allowed = SRC / "domain" / "state_machine.py"
    violations = []
    for path in sorted(SRC.rglob("*.py")):
        if path == allowed:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, (ast.Assign, ast.AugAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                for target in targets:
                    if isinstance(target, ast.Attribute) and target.attr == "state":
                        violations.append(f"{path.relative_to(SRC)}:{node.lineno}")
    assert violations == []


def test_no_pii_fields_passed_to_log_calls():
    log_methods = {"debug", "info", "warning", "error", "critical", "exception"}
    pii_terms = ("shipping_address", "ship_to", "phone", "email", "line1")
    violations = []
    for path in sorted(SRC.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr in log_methods
            ):
                rendered = ast.unparse(node)
                if any(term in rendered for term in pii_terms):
                    violations.append(f"{path.relative_to(SRC)}:{node.lineno}")
    assert violations == []
