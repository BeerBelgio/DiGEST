"""Reviewed baseline parameters, independently overridable in laboratory fixtures.

No dependency on private metrics, historical artifacts, SVG templates, or LIVE.
Changing these values intentionally changes the visual result; deterministic
per-origin seeds remain stable.
"""
from __future__ import annotations
from dataclasses import dataclass, asdict
from math import isfinite


@dataclass(frozen=True)
class Style:
    leaf_shrink: float = 0.90
    canopy_spread: float = 1.0
    canopy_outward_bias: float = 0.0
    canopy_center_relief: float = 0.0
    basal_divergence: float = 0.0
    root_irregularity: float = 1.0
    basal_root_variation: float = 0.0
    collar_variation: float = 0.0
    petiole_shortening: float = 0.0
    petiole_straightening: float = 0.0
    lamina_turn: float = 0.0
    secondary_root_flow: float = 0.0
    juvenile_petiole_bias: float = 0.0
    spathe_outline: str = '#7B6D5E'
    spathe_outline_width: float = 1.05

    def validate(self):
        for key, low, high in (
            ('leaf_shrink', .50, 1.30),
            ('canopy_spread', 0.0, 3.0),
            ('canopy_outward_bias', 0.0, 3.0),
            ('canopy_center_relief', 0.0, 3.0),
            ('basal_divergence', 0.0, 3.0),
            ('root_irregularity', 0.0, 3.0),
            ('basal_root_variation', 0.0, 3.0),
            ('collar_variation', 0.0, 2.0),
            ('petiole_shortening', 0.0, 0.32),
            ('petiole_straightening', 0.0, 1.0),
            ('lamina_turn', 0.0, 16.0),
            ('secondary_root_flow', 0.0, 1.0),
            ('juvenile_petiole_bias', 0.0, 0.28),
            ('spathe_outline_width', .2, 2.5),
        ):
            value = getattr(self, key)
            if not isinstance(value, (int, float)) or isinstance(value, bool) or not isfinite(value) or not low <= value <= high:
                raise ValueError(f'Invalid {key}: expected finite value between {low} and {high}')
        if not isinstance(self.spathe_outline,str) or len(self.spathe_outline)!=7 or self.spathe_outline[0]!='#':
            raise ValueError('spathe_outline must be a six-digit hex color')
        try:
            int(self.spathe_outline[1:], 16)
        except ValueError as error:
            raise ValueError('spathe_outline must be a six-digit hex color') from error
        return self

    @classmethod
    def from_dict(cls, data):
        if not isinstance(data, dict) or set(data)-set(asdict(cls())):
            raise ValueError('Unknown or malformed style parameter')
        return cls(**data).validate()


DEFAULT = Style().validate()
