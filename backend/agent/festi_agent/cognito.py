from __future__ import annotations

import logging
from typing import Any

from .config import Settings, get_settings

logger = logging.getLogger("festi_agent.cognito")


class CognitoAuthError(Exception):
    """Raised when an Amazon Cognito JWT cannot be trusted."""


class CognitoAuthenticator:
    """Verify Amazon Cognito user-pool JWTs with the pool JWKS.

    Authentication is optional: when no user pool/client is configured all
    requests remain open for local development. When configured, every
    ``/agent/*`` route requires a valid ``Authorization: Bearer <jwt>``.
    """

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()
        self._jwks_client: Any = None

    @property
    def configured(self) -> bool:
        return bool(self.settings.cognito_user_pool_id and self.settings.cognito_app_client_id)

    @property
    def issuer(self) -> str:
        region = self.settings.cognito_region or self.settings.aws_region
        return f"https://cognito-idp.{region}.amazonaws.com/{self.settings.cognito_user_pool_id}"

    @property
    def jwks_url(self) -> str:
        return f"{self.issuer}/.well-known/jwks.json"

    def status(self) -> dict[str, Any]:
        return {
            "configured": self.configured,
            "required": bool(self.settings.cognito_required),
            "region": self.settings.cognito_region or self.settings.aws_region,
            "user_pool_id": self.settings.cognito_user_pool_id or None,
            "app_client_id": self.settings.cognito_app_client_id or None,
            "issuer": self.issuer if self.configured else None,
            "jwks_url": self.jwks_url if self.configured else None,
        }

    def _client(self):
        if self._jwks_client is None:
            try:
                import jwt  # type: ignore
            except ImportError as exc:  # pragma: no cover - optional dependency
                raise CognitoAuthError("PyJWT is not installed; install requirements.txt to enable Cognito authentication.") from exc
            self._jwks_client = jwt.PyJWKClient(self.jwks_url, cache_keys=True)
        return self._jwks_client

    def verify(self, token: str) -> dict[str, Any]:
        if not self.configured:
            raise CognitoAuthError("Cognito authentication is not configured.")
        token = (token or "").strip()
        if token.lower().startswith("bearer "):
            token = token[7:].strip()
        if not token:
            raise CognitoAuthError("Missing bearer token.")
        try:
            import jwt  # type: ignore
        except ImportError as exc:  # pragma: no cover - optional dependency
            raise CognitoAuthError("PyJWT is not installed; install requirements.txt to enable Cognito authentication.") from exc
        try:
            signing_key = self._client().get_signing_key_from_jwt(token)
            claims = jwt.decode(
                token,
                signing_key.key,
                algorithms=["RS256"],
                issuer=self.issuer,
                options={"require": ["exp", "iss", "sub", "token_use", "client_id"], "verify_aud": False},
            )
            if (claims.get("token_use") != "access"
                or claims.get("client_id") != self.settings.cognito_app_client_id
                or not isinstance(claims.get("sub"), str) or not claims["sub"]):
                raise CognitoAuthError("An access token for this application is required.")
            return dict(claims)
        except CognitoAuthError:
            raise
        except Exception as exc:
            logger.info("Cognito JWT verification failed: %s", exc)
            raise CognitoAuthError("Invalid or expired access token.") from exc


__all__ = ["CognitoAuthError", "CognitoAuthenticator"]
