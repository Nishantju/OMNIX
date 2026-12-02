from sqlalchemy import create_engine, text
from sqlalchemy.orm import declarative_base, sessionmaker

from config.settings import DATABASE_URL


# ============================================================
# DATABASE ENGINE
# ============================================================

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False}
    if DATABASE_URL.startswith("sqlite")
    else {},
    pool_pre_ping=True
)


# ============================================================
# DATABASE SESSION
# ============================================================

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)


# ============================================================
# DECLARATIVE BASE
# ============================================================

Base = declarative_base()


# ============================================================
# DATABASE SESSION MANAGEMENT
# ============================================================

def get_db():

    db = SessionLocal()

    try:
        yield db

    finally:
        db.close()


# ============================================================
# DATABASE CONNECTION TEST
# ============================================================

def test_connection():

    try:

        with engine.connect() as connection:

            result = connection.execute(text("SELECT 1"))

            value = result.scalar()

            if value == 1:
                return True, "Database connection successful."

    except Exception as error:

        return False, str(error)

    return False, "Database connection failed."



def create_database_tables():
    from database import models

    Base.metadata.create_all(bind=engine)

    return True
