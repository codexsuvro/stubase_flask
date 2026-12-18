import os
from dotenv import load_dotenv
from datetime import timedelta

load_dotenv()

class Config:
    SECRET_KEY = os.getenv("SECRET_KEY")

    # Web server port for the dev/WSGI server (run.py).
    PORT = int(os.getenv("PORT", "5000"))
    # Whether run.py boots the Werkzeug server in debug mode. Default keeps
    # the current developer workflow; set FLASK_DEBUG=false for deployment.
    DEBUG = os.getenv("FLASK_DEBUG", "true").lower() in {"1", "true", "yes"}
    
    SQLALCHEMY_DATABASE_URI = os.getenv("SQLALCHEMY_DATABASE_URI")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    R2_ACCOUNT_ID = os.getenv("R2_ACCOUNT_ID")
    R2_ENDPOINT_URL = os.getenv("R2_ENDPOINT_URL")
    R2_ACCESS_KEY_ID = os.getenv("R2_ACCESS_KEY_ID")
    R2_SECRET_ACCESS_KEY = os.getenv("R2_SECRET_ACCESS_KEY")
    R2_BUCKET_NAME = os.getenv("R2_BUCKET_NAME")
    R2_SIGNED_URL_TTL_SECONDS = 300
    ASSIGNMENT_PDF_MAX_BYTES = 2 * 1024 * 1024
    MAX_CONTENT_LENGTH = 3 * 1024 * 1024
    MAIL_SERVER = os.getenv("MAIL_SERVER")
    MAIL_PORT = os.getenv("MAIL_PORT", "587")
    MAIL_USERNAME = os.getenv("MAIL_USERNAME")
    MAIL_PASSWORD = os.getenv("MAIL_PASSWORD")
    MAIL_USE_TLS = os.getenv("MAIL_USE_TLS", "true")
    MAIL_FROM_ADDRESS = os.getenv("MAIL_FROM_ADDRESS")
    MAIL_FROM_NAME = os.getenv("MAIL_FROM_NAME", "StuBase")
    
    # ======================
    # JWT Configuration
    # ======================
    JWT_SECRET_KEY=os.getenv("JWT_SECRET_KEY")
    OPENAPI_COMPONENTS = {
        "securitySchemes": {
            "bearerAuth": {
                "type": "http",
                "scheme": "bearer",
                "bearerFormat": "JWT",
            }
        }
    }
    OPENAPI_SWAGGER_UI_CONFIG = {
        "defaultModelsExpandDepth": -1,
    }
    JWT_ACCESS_TOKEN_EXPIRES=timedelta(minutes=30)
    JWT_REFRESH_TOKEN_EXPIRES=timedelta(days=7)
    JWT_TOKEN_LOCATION=["headers"]
    JWT_HEADER_NAME="Authorization"
    JWT_HEADER_TYPE="Bearer"
    
    # ==================================
    # Swagger / OpenAPI configuration
    # ==================================
    API_TITLE = "StuBase Management API"
    API_VERSION = "v1"
    OPENAPI_VERSION = "3.0.3"
    OPENAPI_URL_PREFIX = "/"
    OPENAPI_SWAGGER_UI_PATH = "/swagger-ui"
    OPENAPI_SWAGGER_UI_URL = "https://cdn.jsdelivr.net/npm/swagger-ui-dist/"

    # ========================================================================
    # Production readiness
    #
    # Every value below is overridable via environment variables and has a
    # safe default so the application still boots in a bare development
    # environment (no Redis, no Docker). Production values are supplied by
    # .env / docker-compose (see .env.example).
    # ========================================================================

    # --- Database pooling ------------------------------------------------
    # pre_ping keeps long-lived WSGI workers healthy across DB restarts.
    SQLALCHEMY_ECHO = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_size": int(os.getenv("SQLALCHEMY_POOL_SIZE", "10")),
        "max_overflow": int(os.getenv("SQLALCHEMY_MAX_OVERFLOW", "20")),
        "pool_recycle": int(os.getenv("SQLALCHEMY_POOL_RECYCLE", "1800")),
        "pool_pre_ping": True,
    }

    # --- Redis / Celery --------------------------------------------------
    # Single Redis URL reused as the Celery broker, result backend, cache
    # backend and rate-limit store when the corresponding *_URL/URI vars are
    # not overridden.
    REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    CELERY_BROKER_URL = os.getenv("CELERY_BROKER_URL", REDIS_URL)
    CELERY_RESULT_BACKEND = os.getenv("CELERY_RESULT_BACKEND", REDIS_URL)
    CELERY_TASK_DEFAULT_QUEUE = os.getenv("CELERY_TASK_QUEUE", "stubase")
    # Background task dispatch: when True, tasks are enqueued to the broker;
    # when False (dev default), the same work can run in-process via CLI so
    # the app has no hard runtime dependency on Redis.
    CELERY_ENABLED = os.getenv("CELERY_ENABLED", "false").lower() in {"1", "true", "yes"}
    CELERY_TASK_TIME_LIMIT = int(os.getenv("CELERY_TASK_TIME_LIMIT", "300"))

    # --- Caching (flask-caching) -----------------------------------------
    # "SimpleCache" = in-memory (dev, no Redis needed); "RedisCache" = shared
    # cache (production, reads CACHE_REDIS_URL).
    CACHE_TYPE = os.getenv("CACHE_TYPE", "SimpleCache")
    CACHE_REDIS_URL = os.getenv("CACHE_REDIS_URL", REDIS_URL)
    CACHE_DEFAULT_TIMEOUT = int(os.getenv("CACHE_DEFAULT_TIMEOUT", "300"))
    CACHE_KEY_PREFIX = "stubase:"

    # --- Rate limiting (flask-limiter) -----------------------------------
    RATELIMIT_ENABLED = os.getenv("RATELIMIT_ENABLED", "true").lower() in {"1", "true", "yes"}
    # "memory://" for dev; point at redis in production for shared limits.
    RATELIMIT_STORAGE_URI = os.getenv("RATELIMIT_STORAGE_URI", "memory://")
    RATELIMIT_DEFAULT = os.getenv("RATELIMIT_DEFAULT", "1000 per hour")
    # Stricter limit for the authentication endpoint.
    RATELIMIT_LOGIN = os.getenv("RATELIMIT_LOGIN", "20 per minute")
    # Stricter limit for report/export generation.
    RATELIMIT_EXPORT = os.getenv("RATELIMIT_EXPORT", "30 per hour")

    # --- Observability ---------------------------------------------------
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
    # "text" (human-readable) or "json" (structured, for log aggregators).
    LOG_FORMAT = os.getenv("LOG_FORMAT", "text")
    REQUEST_ID_ENABLED = os.getenv("REQUEST_ID_ENABLED", "true").lower() in {"1", "true", "yes"}
    SENTRY_DSN = os.getenv("SENTRY_DSN")
    SENTRY_ENVIRONMENT = os.getenv("SENTRY_ENVIRONMENT", "development")
    SENTRY_TRACES_SAMPLE_RATE = float(os.getenv("SENTRY_TRACES_SAMPLE_RATE", "0.0"))
    METRICS_ENABLED = os.getenv("METRICS_ENABLED", "true").lower() in {"1", "true", "yes"}