from sqlalchemy import String, BigInteger, DateTime, Integer, func
from sqlalchemy.orm import Mapped, mapped_column
from app.db.database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True
    )

    google_id: Mapped[str | None] = mapped_column(
        String(255),
        unique=True,
        nullable=True
    )

    name: Mapped[str] = mapped_column(String(150))

    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        index=True
    )

    avatar_url: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True
    )

    provider: Mapped[str] = mapped_column(
        String(30),
        default="google"
    )

    role: Mapped[str] = mapped_column(
        String(30),
        default="user"
    )

    created_at: Mapped[DateTime] = mapped_column(
        DateTime,
        server_default=func.now()
    )