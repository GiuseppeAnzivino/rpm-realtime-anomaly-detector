"""DATA ACCESS LAYER (REFRESH TOKEN ORM MODEL)
    Description: Defines the SQLAlchemy ORM model for refresh tokens issued at login.
    Responsibility: Maps refresh tokens to the refresh_tokens table, storing only the token hash together with expiration and revocation timestamps.
    Independence: Provides the structural representation of a refresh token without implementing token generation, rotation, or persistence operations.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Standard library imports
from datetime import datetime, timezone
import uuid

# Third-party ORM and column types
from sqlalchemy import DateTime, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

# Internal application import
from data.models.base import Base

#endregion

#region Refresh Token ORM Model

class RefreshToken(Base):
    """
    ORM model representing a refresh token issued at login.

    Only the SHA-256 hash of the token is stored, never the token itself, so a
    database leak does not expose tokens that can be used. A token is revoked by
    setting revoked_at; rows are deleted together with their user.
    """

    __tablename__ = "refresh_tokens"

    #region Primary key

    token_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    #endregion

    #region Foreign Key

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.user_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    #endregion

    #region Hash Code

    token_hash: Mapped[str] = mapped_column(
        String(64),
        unique=True,
        index=True,
        nullable=False,
    )

    #endregion

    #region Audit Information

    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    #endregion

#endregion
