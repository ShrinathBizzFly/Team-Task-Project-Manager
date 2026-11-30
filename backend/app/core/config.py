import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

class Settings:
    database_url = os.getenv("DATABASE_URL", "postgresql+psycopg://postgres:postgres@localhost:5432/team_tasks")
    secret_key = os.getenv("SECRET_KEY", "dev-only-change-this-key-before-deployment")
    algorithm = "HS256"
    access_token_minutes = int(os.getenv("ACCESS_TOKEN_MINUTES", "60"))
    cors_origins = [origin.strip() for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:5174,http://127.0.0.1:5174,http://localhost:5175,http://127.0.0.1:5175,https://team-task-project-manager.vercel.app",
    ).split(",") if origin.strip()]
    notifications_scheduler_enabled = os.getenv("NOTIFICATIONS_SCHEDULER_ENABLED", "true").strip().lower() not in {"0", "false", "no"}
    notification_scan_interval_seconds = max(30, int(os.getenv("NOTIFICATION_SCAN_INTERVAL_SECONDS", "300")))
    notification_deadline_soon_days = max(0, int(os.getenv("NOTIFICATION_DEADLINE_SOON_DAYS", "1")))

settings = Settings()
