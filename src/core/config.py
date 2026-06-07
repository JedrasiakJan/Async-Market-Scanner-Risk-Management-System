from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field

class Settings(BaseSettings):
    # Ustawiamy domyślnie None, ale Pydantic i tak wymusi walidację stringa z .env
    DATABASE_URL: str = Field(default=None)  # type: ignore
    DISCORD_WEBHOOK_URL: str = Field(default=None)  # type: ignore

    model_config = SettingsConfigDict(
        env_file=".env", 
        env_file_encoding="utf-8",
        extra="ignore"
    )

# Inicjalizacja bez żadnych argumentów - czysto i elegancko
settings = Settings()

if __name__ == "__main__":
    print("=== TEST KONFIGURACJI ===")
    print(f"Wczytany URL bazy: {settings.DATABASE_URL}")
    print(f"Wczytany Webhook Discorda: {settings.DISCORD_WEBHOOK_URL}")