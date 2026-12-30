"""
Paddy Farming Assistant - Passwordless Login OTP ORM Model
Maintains cryptographically hashed 6-digit login OTP records with single-use
invalidation, attempt limits, resend cooldown tracking, and 5-minute expiration.
"""

import uuid
from datetime import datetime

from sqlalchemy import String, Boolean, DateTime, Integer, func, text, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class LoginOTP(Base):
    """
    One-time passcode session for passwordless farmer sign-in.
    Strictly isolated from PasswordResetOTP and stores only Argon2id hashes.
    """
    __tablename__ = "login_otps"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
        comment="Primary UUID key for login OTP session",
    )
    farmer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("farmers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="Associated registered farmer ID",
    )
    mobile_number: Mapped[str] = mapped_column(
        String(25),
        nullable=False,
        comment="Raw mobile number entered during login OTP request",
    )
    normalized_mobile: Mapped[str] = mapped_column(
        String(25),
        nullable=False,
        index=True,
        comment="E.164 normalized phone identity (+91XXXXXXXXXX)",
    )
    otp_hash: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Cryptographically hashed 6-digit OTP (Argon2id)",
    )
    attempts: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default=text("0"),
        nullable=False,
        comment="Number of incorrect OTP verification attempts",
    )
    max_attempts: Mapped[int] = mapped_column(
        Integer,
        default=5,
        server_default=text("5"),
        nullable=False,
        comment="Maximum allowed incorrect attempts before session lockout",
    )
    is_used: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=text("false"),
        nullable=False,
        comment="Flag indicating login OTP was consumed or invalidated (single use)",
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="OTP expiration timestamp in UTC (5 minutes from dispatch)",
    )
    last_resend_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="Timestamp of latest OTP dispatch for 60s resend cooldown",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        comment="Record creation timestamp in UTC",
    )

    def __repr__(self) -> str:
        return (
            f"<LoginOTP(id={self.id}, farmer_id={self.farmer_id}, "
            f"used={self.is_used}, attempts={self.attempts})>"
        )
