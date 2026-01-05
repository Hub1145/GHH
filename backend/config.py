import json
import os
from typing import List, Optional

class Settings:
    def __init__(self):
        self.load_config()

    def load_config(self):
        config_path = os.getenv("CONFIG_PATH", "backend/config.json")
        try:
            with open(config_path, "r") as f:
                config_data = json.load(f)
        except FileNotFoundError:
            raise FileNotFoundError(f"Configuration file not found at {config_path}")
        except json.JSONDecodeError:
            raise ValueError(f"Error decoding JSON from {config_path}")

        self.PROJECT_NAME: str = config_data.get("PROJECT_NAME", "AlgoBridge API")
        self.PROJECT_VERSION: str = config_data.get("PROJECT_VERSION", "0.1.0")
        self.DATABASE_URL: str = config_data.get("DATABASE_URL", "postgresql://docker_pg_user:docker_pg_password@db:5432/docker_pg_db")
        self.JWT_SECRET_KEY: str = config_data.get("JWT_SECRET_KEY", "a5b8c1d4e7f0a3b6c9d2e5f8a1b4c7d0e3f6a9b2c5d8e1f4a7b0c3d6e9f2a5b8")
        self.ALGORITHM: str = config_data.get("ALGORITHM", "HS256")
        self.ACCESS_TOKEN_EXPIRE_MINUTES: int = config_data.get("ACCESS_TOKEN_EXPIRE_MINUTES", 60 * 24 * 7)
        self.EMAIL_VERIFICATION_TOKEN_EXPIRE_HOURS: int = config_data.get("EMAIL_VERIFICATION_TOKEN_EXPIRE_HOURS", 48)
        self.PASSWORD_RESET_TOKEN_EXPIRE_HOURS: int = config_data.get("PASSWORD_RESET_TOKEN_EXPIRE_HOURS", 1)
        self.API_ENCRYPTION_KEY: str = config_data.get("API_ENCRYPTION_KEY", "f9e8d7c6b5a4f3e2d1c0b9a8f7e6d5c4b3a2f1e0d9c8b7a6f5e4d3c2b1a0f9e8")
        self.SMTP_TLS: bool = config_data.get("SMTP_TLS", True)
        self.SMTP_PORT: int = config_data.get("SMTP_PORT", 587)
        self.SMTP_HOST: str = config_data.get("SMTP_HOST", "your_smtp_host_here")
        self.SMTP_USER: str = config_data.get("SMTP_USER", "your_smtp_username_here")
        self.SMTP_PASSWORD: str = config_data.get("SMTP_PASSWORD", "your_smtp_password_here")
        self.EMAILS_FROM_EMAIL: str = config_data.get("EMAILS_FROM_EMAIL", "noreply@algobridge.online")
        self.EMAILS_FROM_NAME: str = config_data.get("EMAILS_FROM_NAME", "AlgoBridge Platform")
        self.FRONTEND_URL: str = config_data.get("FRONTEND_URL", "https://algobridge.online")
        self.ALLOWED_ORIGINS: List[str] = config_data.get("ALLOWED_ORIGINS", ["https://algobridge.online", "https://www.algobridge.online"])
        self.REFERRAL_COMMISSION_RATE: float = config_data.get("REFERRAL_COMMISSION_RATE", 0.10)
        self.REFERRAL_MINIMUM_PAYOUT_USD: float = config_data.get("REFERRAL_MINIMUM_PAYOUT_USD", 20.00)
        self.DEFAULT_STRATEGY_CAPITAL: float = config_data.get("DEFAULT_STRATEGY_CAPITAL", 10000.0)
        self.COINBASE_COMMERCE_API_KEY: Optional[str] = config_data.get("COINBASE_COMMERCE_API_KEY", "your_coinbase_commerce_api_key_here")
        self.COINBASE_COMMERCE_WEBHOOK_SECRET: Optional[str] = config_data.get("COINBASE_COMMERCE_WEBHOOK_SECRET", "your_coinbase_commerce_webhook_secret_here")
        self.APP_PAYMENT_SUCCESS_URL: str = config_data.get("APP_PAYMENT_SUCCESS_URL", f"{self.FRONTEND_URL}/payment/success")
        self.APP_PAYMENT_CANCEL_URL: str = config_data.get("APP_PAYMENT_CANCEL_URL", f"{self.FRONTEND_URL}/payment/cancel")
        self.STRATEGIES_DIR: str = config_data.get("STRATEGIES_DIR", "/app/strategies")
        self.ENVIRONMENT: str = config_data.get("ENVIRONMENT", "development") # Added ENVIRONMENT

settings = Settings()

if not settings.DATABASE_URL:
    raise ValueError("DATABASE_URL not set in config.json.")
