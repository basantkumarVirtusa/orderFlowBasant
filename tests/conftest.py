from datetime import date

import pytest

from app import build_container


@pytest.fixture
def clock():
    return lambda: date(2026, 12, 22)


@pytest.fixture
def container(clock):
    return build_container(clock=clock)


@pytest.fixture
def ship_to_east():
    return {
        "name": "Test Customer",
        "line1": "1 Synthetic Way",
        "city": "Springfield",
        "postal_code": "00001",
        "region": "EAST",
        "phone": "+15550000001",
        "email": "customer@example.com",
    }
