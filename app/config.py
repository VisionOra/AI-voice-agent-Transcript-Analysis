from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "sqlite:///./humantruths.db"
    app_name: str = "HumanTruths Interview Analytics"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
