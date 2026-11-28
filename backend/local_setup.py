"""Create credentials for a fresh localhost workspace while preserving existing data."""
import secrets
from pathlib import Path


def main():
    config = Path(".env.local-owner")
    if Path(".env").exists() or config.exists() or Path("data/local-owner.db").exists():
        raise SystemExit("Local setup already exists or a workspace is already configured.")
    with config.open("x", encoding="utf-8") as stream:
        stream.write("DATABASE_URL=sqlite:///./data/local-owner.db\n"
                     "APP_ORIGIN=http://127.0.0.1:3100\n"
                     f"OWNER_PASSWORD={secrets.token_urlsafe(32)}\n")


if __name__ == "__main__":
    main()
