"""AC-10.3: SLA window for order processing. Approved value in specs/admin-metrics_spec.md."""
from datetime import datetime, timedelta

SLA_WINDOW_HOURS = 24
SLA_WINDOW = timedelta(hours=SLA_WINDOW_HOURS)


def is_sla_breach(created_at: datetime, end_at: datetime) -> bool:
    """True when processing from created_at to end_at exceeds the SLA window."""
    return end_at - created_at > SLA_WINDOW
