"""S(ID) Preprocessing Service.

P: D → D'
P(dᵢ) = (normalize ∘ deduplicate ∘ validate_schema ∘ extract_entities)(dᵢ)
"""

__version__ = "2.0.0"
