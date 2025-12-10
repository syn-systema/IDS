"""S(ID) Intuitive Decision System - Common Utilities"""

from sid_common.config import (
    DatabaseConfig,
    KafkaConfig,
    OpenBCIConfig,
    Settings,
    ThresholdConfig,
)
from sid_common.math_utils import (
    agreement,
    categorize_decision,
    compute_implicit_confidence,
    decay,
    fused_score,
    normalize,
    sigmoid,
)

__all__ = [
    # Config
    "Settings",
    "DatabaseConfig",
    "KafkaConfig",
    "ThresholdConfig",
    "OpenBCIConfig",
    # Math utilities
    "decay",
    "sigmoid",
    "normalize",
    "agreement",
    "fused_score",
    "compute_implicit_confidence",
    "categorize_decision",
]
