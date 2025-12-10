"""S(ID) Biometrics Service.

S(BIO): EEGStream → BiometricState
BiometricState := {
  p300_amplitude: Float,      # Decision confidence proxy
  alpha_power: Float,         # Attention/engagement
  theta_power: Float,         # Cognitive load
  ern_detected: Boolean,      # Error awareness signal
  confidence_implicit: [0,1]  # Computed from above
}

Supports mock mode (default) and OpenBCI hardware mode.
"""

__version__ = "2.0.0"
