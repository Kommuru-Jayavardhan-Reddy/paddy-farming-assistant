"""
Paddy Farming Assistant - Security & Authorization FastAPI Dependencies
Provides server-side identity verification, role-based access control, and token parsing.
Guarantees that privilege checks are verified against authentic database records.
"""

import uuid
import logging
from typing import Optional, AsyncGenerator

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decode_access_token
from app.db.session import get_db
from app.db.models.farmer import Farmer
from app.exceptions import InvalidTokenError, TokenExpiredError

logger = logging.getLogger(__name__)

# Bearer token extractor
http_bearer = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(http_bearer),
    db: AsyncSession = Depends(get_db),
) -> Farmer:
    """
    Extracts and validates the JWT Bearer token from the Authorization header.
    Resolves the principal from the PostgreSQL master database and verifies active status.
    
    Raises:
        HTTPException 401: If token is missing, invalid, expired, or user not found/inactive.
    """
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please provide a valid Bearer token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials

    try:
        payload = decode_access_token(token)
    except TokenExpiredError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Access token has expired. Please log in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except (InvalidTokenError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid authentication token: {exc}",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except Exception as exc:
        logger.error("Unexpected error decoding access token: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token validation failed.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    sub = payload.get("sub")
    if not sub:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Malformed token: missing subject identity.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        user_uuid = uuid.UUID(sub)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Malformed token subject identifier.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Resolve authentic user record from PostgreSQL
    result = await db.execute(select(Farmer).where(Farmer.id == user_uuid))
    farmer = result.scalar_one_or_none()

    if not farmer:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated user identity not found in database.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not farmer.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account has been deactivated. Please contact support.",
        )

    return farmer


async def get_optional_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(http_bearer),
    db: AsyncSession = Depends(get_db),
) -> Optional[Farmer]:
    """
    Extracts and validates JWT Bearer token if Authorization header is supplied.
    If no Bearer credentials are supplied, returns None for anonymous callers.
    If Bearer credentials ARE supplied, validates them strictly and rejects invalid or
    expired tokens with HTTP 401/403 instead of silently downgrading to anonymous access.
    """
    if not credentials or not credentials.credentials:
        return None
    return await get_current_user(credentials=credentials, db=db)


async def require_admin(
    current_user: Farmer = Depends(get_current_user),
) -> Farmer:
    """
    Server-side role verification dependency: strictly requires 'admin' role.
    Rejects any request by non-admin users with HTTP 403 Forbidden.
    """
    if current_user.role != "admin":
        logger.warning(
            "Access denied: User '%s' (role='%s') attempted to access Admin endpoint.",
            current_user.username, current_user.role
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrative privileges required to perform this action.",
        )
    return current_user


async def require_farmer(
    current_user: Farmer = Depends(get_current_user),
) -> Farmer:
    """
    Server-side role verification dependency: requires 'farmer' or 'admin' role.
    """
    if current_user.role not in ("farmer", "admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Farmer or Administrator account required.",
        )
    return current_user


__all__ = [
    "http_bearer",
    "get_current_user",
    "get_optional_user",
    "require_admin",
    "require_farmer",
]

