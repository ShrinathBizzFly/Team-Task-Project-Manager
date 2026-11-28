import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

class Settings:
    database_url = os.getenv("DATABASE_URL", "postgresql+psycopg://postgres:postgres@localhost:5432/team_tasks")
    secret_key = os.getenv("SECRET_KEY", "dev-only-change-this-key-before-deployment")
    algorithm = "HS256"
    access_token_minutes = int(os.getenv("ACCESS_TOKEN_MINUTES", "60"))
    cors_origins = os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")

settings = Settings()
