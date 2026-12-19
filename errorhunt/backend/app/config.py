from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str = "postgresql+psycopg://errorhunt:errorhunt@localhost:5432/errorhunt"
    jwt_secret: str = "change-me"
    jwt_expire_minutes: int = 720
    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"
    hindsight_base_url: str = ""
    hindsight_api_key: str = ""
    hindsight_bank_id: str = "errorhunt-incidents"
    band_api_key: str = ""

settings = Settings()
