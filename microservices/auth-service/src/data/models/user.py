"""DATA ACCESS LAYER (USER ORM MODEL)
    Description: Defines the SQLAlchemy ORM model for user accounts.
    Responsibility: Maps registered users to the users table, defining column types, constraints, and default values.
    Independence: Provides the structural representation of a user consumed by the repository and business layers, without implementing persistence operations or business rules.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Standard library imports
from datetime import datetime, timezone
import uuid

# Third-party ORM and column types
from sqlalchemy import Boolean, DateTime, Enum as SAEnum, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

# Internal application import
from data.models.base import Base
from data.enums import UserRole

#endregion

#region User ORM Model

class User(Base):
    """
    ORM model representing a registered user account and its authentication credentials.

    Column defaults (user_id, is_active, created_at) are applied when the row is
    inserted.

    The role field is restricted to the values defined by UserRole.
    """

    __tablename__ = "users"

    #region Primary Key

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    #endregion


    #region Account Information

    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        index=True,
        nullable=False,
    )
    password_hash: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    full_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    #endregion


    #region Authorization and Account Status

    role: Mapped[UserRole] = mapped_column(
        SAEnum(
            UserRole,
            name="user_role",
            native_enum=False,
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        ),
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
    )

    #endregion


    #region Audit Information

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    #endregion


    #region Representation

    def __repr__(self) -> str:
        """
        Returns a safe string representation of the user account.

        Sensitive authentication data, such as the password hash, is deliberately
        excluded to prevent accidental exposure in logs and debugging output.

        Returns:
            A string containing the user's identifier, email, role, and account status.
        """
        role_value = self.role.value if self.role is not None else None
        return (
            f"<User(user_id={self.user_id!r}, email={self.email!r}, "
            f"role={role_value!r}, is_active={self.is_active!r})>"
        )

    #endregion

#endregion
