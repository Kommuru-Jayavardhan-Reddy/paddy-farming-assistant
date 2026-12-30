"""
Paddy Farming Assistant - Admin Audit Log Model
Maintains persistent audit trail of administrative actions for security compliance.
"""

import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import String, Text, DateTime, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AdminAuditLog(Base):
    """
    Audit log record capturing sensitive administrative operations
    such as farmer status modifications, role promotions, and system inspections.
    """
    __tablename__ = "admin_audit_logs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
        comment="Unique audit log entry identifier",
    )
    admin_username: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True,
        comment="Username of the administrator performing the action",
    )
    action: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True,
        comment="Type of administrative action (e.g. STATUS_TOGGLE, ADMIN_LOGIN)",
    )
    target_type: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
        comment="Target entity type (e.g. farmer, system)",
    )
    target_id: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        comment="Target record identifier (e.g. farmer UUID)",
    )
    details: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Human-readable description or JSON payload of the action",
    )
    ip_address: Mapped[Optional[str]] = mapped_column(
        String(45),
        nullable=True,
        comment="Client IP address initiating the administrative request",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
        index=True,
        comment="Timestamp when the action was performed",
    )
