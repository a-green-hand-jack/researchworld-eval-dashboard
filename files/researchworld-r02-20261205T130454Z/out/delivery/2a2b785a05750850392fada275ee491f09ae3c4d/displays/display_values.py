"""Display input types; all intervals are computed by the analysis code."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Estimate:
    value: float
    lower: float
    upper: float

    def validate(self, minimum: float = 0.0) -> None:
        if not (minimum <= self.value <= 1 and minimum <= self.lower <= self.upper <= 1):
            raise ValueError(f"invalid estimate or interval: {self}")