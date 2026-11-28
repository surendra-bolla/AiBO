"""Provision the single owner workspace on a fresh database."""
import argparse
from sqlalchemy import select
from .database import Base, SessionLocal, engine
from .models import Company, Role, User
from .config import settings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--company", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--email", required=True)
    args = parser.parse_args()
    if len(settings.owner_password) < 24:
        parser.error("Set OWNER_PASSWORD to at least 24 characters.")
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        if db.scalar(select(Company).limit(1)) or db.scalar(select(User).limit(1)):
            parser.error("Use a fresh database. Existing company data was preserved.")
        role = Role(name="Owner")
        db.add(role)
        db.flush()
        db.add(Company(id=1, name=args.company, is_demo=False))
        db.flush()
        db.add(User(id=1, company_id=1, role_id=role.id, name=args.name, email=args.email))
        db.commit()


if __name__ == "__main__":
    main()
