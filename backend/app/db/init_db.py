import logging

from sqlalchemy.exc import SQLAlchemyError

from app.db.database import Base, engine
from app.models.user import User  # noqa: F401 - registers the users table

logger = logging.getLogger(__name__)


def init_db() -> bool:
    """Create account tables when a database is reachable.

    The public tools do not need the account database, so an unavailable or
    misconfigured database must not prevent the app from starting.
    """
    try:
        Base.metadata.create_all(bind=engine)
    except (SQLAlchemyError, OSError) as exc:
        logger.warning(
            "Account database is unavailable; starting without it. %s: %s",
            type(exc).__name__,
            exc,
        )
        return False

    logger.info("Account database tables are ready.")
    return True
