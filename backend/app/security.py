"""API key authentication (header: X-API-Key). The key comes from the API_KEY environment variable."""
import hmac
from typing import Optional

from fastapi import Header, HTTPException, status

from .config import get_settings


def key_is_valid(candidate: Optional[str]) -> bool:
    if not candidate:
        return False
    # constant-time comparison avoids timing attacks
    return hmac.compare_digest(candidate.encode(), get_settings().api_key.encode())


def require_api_key(x_api_key: Optional[str] = Header(default=None)) -> None:
    if not key_is_valid(x_api_key):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Missing or invalid API key",
                            headers={"WWW-Authenticate": "ApiKey"})
