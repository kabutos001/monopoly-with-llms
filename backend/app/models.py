from .db import Base  # noqa: F401

# Add our SQLAlchemy models here
# Example:
# class User(Base):
#   __tablename__ = 'users'
#
#   id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
#   email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
#   created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
#   updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
