"""Creates every table in the configured database. For throwaway databases in browser tests."""

from app.persistence.db import engine
from app.persistence.models import Base

Base.metadata.create_all(engine)
