import os
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BASE_DIR / ".env"


def _load_env_file(path: Path) -> None:
    if not path.is_file():
        return

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


_load_env_file(ENV_FILE)


def get_ollama_host() -> str:
    return os.environ.get("OLLAMA_HOST", "127.0.0.1:11435").strip()


def get_ollama_chat_url() -> str:
    host = get_ollama_host()
    if host.startswith(("http://", "https://")):
        return f"{host.rstrip('/')}/api/chat"
    return f"http://{host}/api/chat"


def get_active_model() -> str:
    return os.environ.get("ACTIVE_MODEL", "qwen3-4b:latest").strip()


def get_database_config() -> dict:
    return {
        "host": os.environ.get("DB_HOST", "127.0.0.1").strip(),
        "port": int(os.environ.get("DB_PORT", "3306").strip()),
        "user": os.environ.get("DB_USER", "sales_ai").strip(),
        "password": os.environ.get("DB_PASSWORD", ""),
        "database": os.environ.get("DB_NAME", "perfumes_v2").strip(),
        "charset": os.environ.get("DB_CHARSET", "utf8mb4").strip(),
    }


def get_api_host() -> str:
    return os.environ.get("API_HOST", "127.0.0.1").strip()


def get_api_port() -> int:
    return int(os.environ.get("API_PORT", "8000").strip())
