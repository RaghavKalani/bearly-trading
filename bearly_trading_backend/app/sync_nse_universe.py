from app.database import Base, SessionLocal, engine, ensure_legacy_columns
from app.nse_universe import sync_from_nse


def main():
    ensure_legacy_columns()
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        print(sync_from_nse(db))
    finally:
        db.close()


if __name__ == "__main__":
    main()
