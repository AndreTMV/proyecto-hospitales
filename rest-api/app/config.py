import os


class Settings:
    MONGO_URI: str = os.getenv("MONGO_URI", "mongodb://mdb:27017")
    MONGO_DB: str = os.getenv("MONGO_DB", "sanabase")
    JWT_SECRET: str = os.getenv("JWT_SECRET", "sanabase-dev-secret-change-in-production")
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_HOURS: int = int(os.getenv("JWT_EXPIRE_HOURS", "12"))
    COOKIE_NAME: str = "sanabase_session"
    REQUIRE_AUTH: bool = os.getenv("REQUIRE_AUTH", "false").lower() in ("true", "1", "yes")
    LOGIN_MAX_ATTEMPTS: int = int(os.getenv("LOGIN_MAX_ATTEMPTS", "5"))
    LOGIN_LOCKOUT_MINUTES: int = int(os.getenv("LOGIN_LOCKOUT_MINUTES", "15"))


settings = Settings()
