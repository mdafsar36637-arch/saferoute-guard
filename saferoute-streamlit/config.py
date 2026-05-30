"""Application configuration with environment variable loading."""

from pydantic_settings import BaseSettings
from pydantic import field_validator
from functools import lru_cache
from typing import Optional


class Settings(BaseSettings):
    # App
    APP_NAME: str = "SafeRoute Guardian AI"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    SKIP_DB_INIT: bool = False
    API_PREFIX: str = "/api/v1"
    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://localhost:3001"]

    # Database
    DATABASE_URL: str = "postgresql+asyncpg://saferoute:saferoute@localhost:5432/saferoute_db"
    DATABASE_SYNC_URL: str = "postgresql://saferoute:saferoute@localhost:5432/saferoute_db"

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"

    # Security
    SECRET_KEY: str = "saferoute-guardian-ai-secret-key-change-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours

    # External APIs
    GEMINI_API_KEY: str = ""
    OPENROUTESERVICE_API_KEY: str = ""
    OPENWEATHER_API_KEY: str = ""

    # Firebase
    FIREBASE_CREDENTIALS_PATH: Optional[str] = None

    # Map Configuration
    DEFAULT_CITY_LAT: float = 28.6139  # Delhi
    DEFAULT_CITY_LNG: float = 77.2090

    # Safety Engine Configuration
    CRIME_RISK_WEIGHT: float = 0.20
    ACCIDENT_RISK_WEIGHT: float = 0.15
    CONSTRUCTION_RISK_WEIGHT: float = 0.10
    FLOOD_RISK_WEIGHT: float = 0.12
    LIGHTING_RISK_WEIGHT: float = 0.13
    ISOLATION_RISK_WEIGHT: float = 0.10
    EMERGENCY_RESPONSE_WEIGHT: float = 0.08
    TRAFFIC_SAFETY_WEIGHT: float = 0.05
    WEATHER_RISK_WEIGHT: float = 0.07

    # SOS Configuration
    SOS_ALERT_RADIUS_KM: float = 5.0
    POLICE_SEARCH_RADIUS_KM: float = 10.0
    HOSPITAL_SEARCH_RADIUS_KM: float = 10.0

    # Uploads
    UPLOAD_DIR: str = "uploads"
    MAX_UPLOAD_SIZE_MB: int = 10

    # Rate limiting
    RATE_LIMIT_PER_MINUTE: int = 120

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}

    @field_validator("DEBUG", mode="before")
    @classmethod
    def parse_debug(cls, value):
        if isinstance(value, str) and value.lower() in {"release", "prod", "production"}:
            return False
        return value


@lru_cache()
def get_settings() -> Settings:
    return Settings()
