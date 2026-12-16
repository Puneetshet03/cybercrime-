from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    database_url: str = f"sqlite:///{(BASE_DIR / 'cybercrime_forecast.db').as_posix()}"
    max_upload_size_mb: int = 20
    allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173"
    environment: str = "development"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-4-hydrogen"

    datasets_dir: Path = BASE_DIR / "datasets"
    trained_models_dir: Path = BASE_DIR / "trained_models"
    logs_dir: Path = BASE_DIR / "logs"
    firebase_web_api_key: str = ""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def resolved_firebase_api_key(self) -> str:
        if self.firebase_web_api_key.strip():
            return self.firebase_web_api_key.strip()
        root_env = BASE_DIR.parent.parent / ".env"
        if root_env.exists():
            try:
                for line in root_env.read_text(encoding="utf-8").splitlines():
                    stripped = line.strip()
                    if stripped.startswith("VITE_FIREBASE_API_KEY="):
                        return stripped.split("=", 1)[1].strip().strip('"').strip("'")
            except OSError:
                pass
        return ""


settings = Settings()
settings.datasets_dir.mkdir(parents=True, exist_ok=True)
settings.trained_models_dir.mkdir(parents=True, exist_ok=True)
settings.logs_dir.mkdir(parents=True, exist_ok=True)
