"""AC-07: shipping cost from zone and weight rules. Money is fixed-point Decimal only (NFR-01).

PLACEHOLDER RATES: no spec file defines shipping zones or weight tiers. The table below holds
synthetic placeholder values for local runs and tests. They are not approved business rules and
must be replaced by the owning team's rates before any production use.
"""
from dataclasses import dataclass
from decimal import Decimal
from typing import Mapping

from domain.errors import InvalidRequestError
from domain.money import to_money


@dataclass(frozen=True)
class WeightTier:
    max_grams: int | None  # inclusive upper bound; None means unbounded
    surcharge: Decimal


@dataclass(frozen=True)
class ShippingRateTable:
    zone_by_region: Mapping[str, str]
    default_zone: str
    zone_base_fee: Mapping[str, Decimal]
    weight_tiers: tuple[WeightTier, ...]

    def zone_for(self, region: str | None) -> str:
        return self.zone_by_region.get(region or "", self.default_zone)

    def cost(self, region: str | None, weight_grams: int) -> Decimal:
        if isinstance(weight_grams, bool) or not isinstance(weight_grams, int) or weight_grams <= 0:
            raise InvalidRequestError("shipment weight must be a positive integer of grams")
        base = self.zone_base_fee[self.zone_for(region)]
        for tier in self.weight_tiers:
            if tier.max_grams is None or weight_grams <= tier.max_grams:
                return to_money(base + tier.surcharge)
        raise InvalidRequestError("no weight tier covers this shipment")


PLACEHOLDER_RATE_TABLE = ShippingRateTable(
    zone_by_region={"EAST": "ZONE-A", "WEST": "ZONE-B"},
    default_zone="ZONE-C",
    zone_base_fee={
        "ZONE-A": Decimal("4.00"),
        "ZONE-B": Decimal("6.00"),
        "ZONE-C": Decimal("9.00"),
    },
    weight_tiers=(
        WeightTier(max_grams=1000, surcharge=Decimal("0.00")),
        WeightTier(max_grams=5000, surcharge=Decimal("2.50")),
        WeightTier(max_grams=None, surcharge=Decimal("6.00")),
    ),
)
