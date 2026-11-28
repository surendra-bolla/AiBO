from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    app_name: str = "AiBO"
    database_url: str = "sqlite:///./data/operator.db"
    vllm_base_url: str = "http://127.0.0.1:11434/v1"
    vllm_api_key: str = "local"
    vllm_model: str = "qwen2.5:1.5b"
    owner_password: str = ""
    app_origin: str = "http://localhost:3000"
    tunnel_origin: str = ""
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from: str = "operator@example.com"
    max_upload_mb: int = 10
    model_config = SettingsConfigDict(env_file=(".env.local-owner", ".env"), extra="ignore")

settings = Settings()
