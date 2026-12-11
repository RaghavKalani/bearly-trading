"""Create feature tables and add columns missing from existing SQLite databases."""
from app.database import Base, engine, ensure_legacy_columns
from app import models

ensure_legacy_columns()
Base.metadata.create_all(bind=engine)

print("Bearly Trading feature schema is ready.")
