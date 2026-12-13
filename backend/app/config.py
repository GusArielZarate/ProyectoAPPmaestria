"""Configuración central. Todo se lee de variables de entorno (o de un archivo .env).

Para migrar a AWS en el futuro basta con cambiar STORAGE_BACKEND=s3 y EMAIL_BACKEND=ses
(y completar las variables AWS_*), sin tocar el código de los módulos.
"""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Plataforma de Cursos Preparatorios de Maestrías"
    environment: str = "development"

    # Base de datos
    database_url: str = "sqlite:///./maestria.db"

    # Seguridad
    secret_key: str = "cambia-esta-clave-en-produccion"
    access_token_expire_minutes: int = 480
    jwt_algorithm: str = "HS256"
    cors_origins: str = "http://localhost:4200"

    # Almacenamiento de documentos: "local" (por defecto) | "s3" (pendiente de habilitar)
    storage_backend: str = "local"
    storage_local_path: str = "./storage_privado"
    max_upload_mb: int = 10
    allowed_extensions: str = "pdf,doc,docx,xls,xlsx,ppt,pptx,zip,png,jpg,jpeg"

    # Correo: "console" (guarda .eml en disco) | "smtp" | "ses" (pendiente de habilitar)
    email_backend: str = "console"
    email_from: str = "no-reply@maestrias.local"
    email_outbox_path: str = "./outbox"
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_user: str | None = None
    smtp_password: str | None = None
    smtp_tls: bool = False
    frontend_url: str = "http://localhost:4200"

    # AWS (solo se usan cuando se habilite S3/SES)
    aws_region: str | None = None
    aws_s3_bucket: str | None = None
    aws_ses_configuration_set: str | None = None

    # Alertas programadas
    scheduler_enabled: bool = True
    alerts_hour_utc: int = 12  # hora diaria en que corre el job de alertas
    alert_days: str = "15,10,5,3,1"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def alert_days_list(self) -> list[int]:
        return sorted({int(d) for d in self.alert_days.split(",") if d.strip()}, reverse=True)

    @property
    def allowed_extension_set(self) -> set[str]:
        return {e.strip().lower() for e in self.allowed_extensions.split(",") if e.strip()}


@lru_cache
def get_settings() -> Settings:
    return Settings()
