"""Configuration management for S(ID) system.

Uses pydantic-settings for environment-based configuration.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class DatabaseConfig(BaseSettings):
    """Database connection configuration."""

    model_config = SettingsConfigDict(env_prefix="", env_file=".env", extra="ignore")

    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "sid_system"
    postgres_user: str = "sid"
    postgres_password: str = ""

    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: str = ""

    redis_url: str = "redis://localhost:6379"

    @property
    def postgres_dsn(self) -> str:
        """Get PostgreSQL connection string."""
        return (
            f"postgresql://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def postgres_async_dsn(self) -> str:
        """Get async PostgreSQL connection string."""
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )


class KafkaConfig(BaseSettings):
    """Kafka configuration."""

    model_config = SettingsConfigDict(env_prefix="", env_file=".env", extra="ignore")

    kafka_bootstrap_servers: str = "localhost:9092"
    kafka_consumer_group: str = "sid-default"

    # Topic names
    topic_data_ingested: str = "sid.data.ingested"
    topic_data_processed: str = "sid.data.processed"
    topic_truth_validated: str = "sid.truth.validated"
    topic_ai_scored: str = "sid.ai.scored"
    topic_analyst_scored: str = "sid.analyst.scored"
    topic_biometric_updated: str = "sid.biometric.updated"
    topic_decision_fused: str = "sid.decision.fused"


class ThresholdConfig(BaseSettings):
    """Algorithm threshold configuration.

    Default values from claude.md specification.
    """

    model_config = SettingsConfigDict(env_prefix="", env_file=".env", extra="ignore")

    # Truth validation
    truth_threshold: float = 0.70

    # Fusion
    divergence_threshold: float = 0.30

    # Biometrics (microvolts)
    ern_threshold: float = -8.0
    p300_baseline: float = 5.0

    # Recency decay
    recency_half_life_hours: float = 168.0  # 7 days

    # Truth score weights (must sum to 1.0)
    weight_source: float = 0.25
    weight_corroboration: float = 0.30
    weight_recency: float = 0.20
    weight_consistency: float = 0.25

    # Decision category thresholds
    high_agreement_threshold: float = 0.8
    moderate_agreement_threshold: float = 0.5


class OpenBCIConfig(BaseSettings):
    """OpenBCI / BrainFlow configuration."""

    model_config = SettingsConfigDict(env_prefix="", env_file=".env", extra="ignore")

    # Mode: mock | openbci
    biometrics_mode: str = "mock"

    # Mock scenarios: random | high_confidence | low_confidence | error_detected
    biometrics_mock_scenario: str = "random"

    # OpenBCI hardware settings
    openbci_board_type: str = "synthetic"  # synthetic, cyton, cyton_daisy
    openbci_serial_port: str | None = None
    openbci_sampling_rate: int = 250

    # BrainFlow board IDs
    @property
    def brainflow_board_id(self) -> int:
        """Map board type to BrainFlow board ID."""
        board_map = {
            "synthetic": -1,  # SYNTHETIC_BOARD
            "cyton": 0,  # CYTON_BOARD
            "cyton_daisy": 2,  # CYTON_DAISY_BOARD
            "playback": -3,  # PLAYBACK_FILE_BOARD
        }
        return board_map.get(self.openbci_board_type, -1)


class Settings(BaseSettings):
    """Aggregated settings for all components."""

    model_config = SettingsConfigDict(env_prefix="", env_file=".env", extra="ignore")

    # Service identification
    service_name: str = "sid-system"
    environment: str = "development"
    debug: bool = False

    # API Keys
    anthropic_api_key: str = ""

    # Sub-configurations
    @property
    def database(self) -> DatabaseConfig:
        return DatabaseConfig()

    @property
    def kafka(self) -> KafkaConfig:
        return KafkaConfig()

    @property
    def thresholds(self) -> ThresholdConfig:
        return ThresholdConfig()

    @property
    def openbci(self) -> OpenBCIConfig:
        return OpenBCIConfig()


# Singleton instance
_settings: Settings | None = None


def get_settings() -> Settings:
    """Get or create the settings singleton."""
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
