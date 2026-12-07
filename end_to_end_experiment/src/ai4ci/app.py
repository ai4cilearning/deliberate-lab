"""Environment settings for the Firebase Cloud Functions API."""

import os
from dataclasses import dataclass

from dotenv import load_dotenv

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class AppConfig:
    # Base URL of the deployed Cloud Functions, e.g.
    # "https://us-central1-<your-project-id>.cloudfunctions.net"
    functions_base_url: str
    # Firebase web API key: `apiKey` in frontend/firebase_config.ts (public, not a secret)
    firebase_web_api_key: str
    # Firebase refresh token of the signed-in experimenter (keep it secret).
    # DevTools > Application > IndexedDB > firebaseLocalStorageDb > firebaseLocalStorage
    # > value.stsTokenManager.refreshToken
    refresh_token: str
    # True: call the localhost API. False: call the deployed API.
    is_local: bool = False

    @classmethod
    def from_env(cls) -> "AppConfig":
        load_dotenv(os.path.join(ROOT, ".env"))
        return cls(
            functions_base_url=os.environ.get("FUNCTIONS_BASE_URL", "").rstrip("/"),
            firebase_web_api_key=os.environ.get("FIREBASE_WEB_API_KEY", ""),
            refresh_token=os.environ.get("REFRESH_TOKEN", ""),
            is_local=os.environ.get("ISLOCAL", "").lower() in ("1", "true", "yes"),
        )

    @property
    def token_url(self) -> str:
        return (
            "http://127.0.0.1:9099/securetoken.googleapis.com/v1/token"
            if self.is_local
            else "https://securetoken.googleapis.com/v1/token"
        )

    def validate(self) -> None:
        if not (self.functions_base_url and self.firebase_web_api_key and self.refresh_token):
            raise ConfigError("Set FUNCTIONS_BASE_URL, FIREBASE_WEB_API_KEY and REFRESH_TOKEN.")
