"""Customer order submission: intake (AC-01) followed by the pre-confirmation gate (AC-02, AC-03, AC-05).

Only customers may submit orders. The owning customer is always the authenticated actor, never a
value taken from the request body.
"""
from domain.access_policy import authorize_customer
from domain.models import User
from services.order_intake import OrderIntakeService
from services.validation_gate import PreConfirmationGate, ValidationResult


class OrderSubmissionService:
    def __init__(self, intake: OrderIntakeService, gate: PreConfirmationGate) -> None:
        self._intake = intake
        self._gate = gate

    def submit_as(self, actor: User, lines: list[dict], ship_to: dict) -> ValidationResult:
        authorize_customer(actor)
        order = self._intake.submit(customer_id=actor.user_id, lines=lines, ship_to=ship_to)
        return self._gate.validate(order.order_id)
