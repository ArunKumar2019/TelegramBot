from dataclasses import dataclass
from enum import Enum
from typing import Optional

from app.market.models import OptionSide


class Metric(str, Enum):
    OI = "oi"
    LTP = "ltp"
    PCR = "pcr"


class Operator(str, Enum):
    GT = ">"
    LT = "<"


@dataclass(frozen=True)
class AlertRule:
    rule_id: str
    index_code: str
    metric: Metric
    operator: Operator
    threshold: float
    strike: Optional[int] = None
    side: Optional[OptionSide] = None
    expiry: Optional[str] = None
    cooldown_minutes: int = 20

    def __post_init__(self) -> None:
        if not self.rule_id.strip():
            raise ValueError("rule_id cannot be empty")
        if self.cooldown_minutes < 0:
            raise ValueError("cooldown_minutes cannot be negative")
        if self.metric in (Metric.OI, Metric.LTP):
            if self.strike is None or self.side is None:
                raise ValueError("OI and LTP rules require strike and side")