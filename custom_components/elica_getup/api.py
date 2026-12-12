"""Async API client for the Elica Connect cloud."""
from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Any

import aiohttp

from .const import (
    AUTH_BASIC,
    DATA_MODEL_KEYS,
    DEFAULT_TIMEOUT,
    FILTER_CHARCOAL,
    FILTER_GREASE,
    FILTERS_BY_TYPE,
    URL_DEVICES,
    URL_TOKEN,
)

_LOGGER = logging.getLogger(__name__)

# Refresh token proactively this many seconds before expiry
_TOKEN_EXPIRY_MARGIN_SECONDS = 60


class ElicaApiError(Exception):
    """Base exception for Elica API errors."""


class ElicaAuthError(ElicaApiError):
    """Exception raised when authentication fails."""


class ElicaConnectionError(ElicaApiError):
    """Exception raised when communication with the Elica cloud fails."""


def _safe_int(value: Any) -> int | None:
    """Safely coerce a dataModel value to int without crashing on floats/None."""
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(float(value))
    except (ValueError, TypeError):
        return None


def _normalize_device(raw_device: dict[str, Any]) -> dict[str, Any]:
    """Normalize a raw Elica device payload into a flat dictionary."""
    device = dict(raw_device)
    data_model = device.get("dataModel")
    if isinstance(data_model, dict):
        for key in DATA_MODEL_KEYS:
            if key in data_model:
                parsed = _safe_int(data_model[key])
                if parsed is not None:
                    device[key] = parsed

    filters = device.get("filters")
    filters_by_type: dict[str, dict[str, Any]] = {}
    if isinstance(filters, list):
        for flt in filters:
            if not isinstance(flt, dict):
                continue
            flt_type = flt.get("type")
            efficiency = _safe_int(flt.get("efficiency"))
            filter_id = _safe_int(flt.get("id"))
            if isinstance(flt_type, str):
                filters_by_type[flt_type] = {
                    "id": filter_id,
                    "efficiency": efficiency,
                    "status": flt.get("status"),
                    "last_reset": flt.get("lastReset"),
                    "is_resettable": bool(flt.get("isResettable", False)),
                }
            if efficiency is None:
                continue
            if flt_type == "charcoal":
                device[FILTER_CHARCOAL] = efficiency
            elif flt_type == "grease":
                device[FILTER_GREASE] = efficiency
    device[FILTERS_BY_TYPE] = filters_by_type

    return device


class ElicaApiClient:
    """Client for Elica Connect cloud API with automatic token management."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        username: str,
        password: str,
        app_uuid: str,
        timeout: int = DEFAULT_TIMEOUT,
    ) -> None:
        self._session = session
        self._username = username
        self._password = password
        self._app_uuid = app_uuid
        self._timeout = aiohttp.ClientTimeout(total=timeout)
        self._token: str | None = None
        self._token_expires_at: float | None = None
        self._token_lock = asyncio.Lock()

    @property
    def has_token(self) -> bool:
        """Return True if a non-expired token is currently cached."""
        if not self._token:
            return False
        if self._token_expires_at is None:
            return True
        return time.monotonic() < self._token_expires_at

    async def async_authenticate(self, *, force: bool = False) -> str:
        """Acquire or reuse an OAuth access token."""
        async with self._token_lock:
            if not force and self.has_token and self._token is not None:
                return self._token

            auth_payload = {
                "scope": "default",
                "grant_type": "password",
                "username": self._username,
                "password": self._password,
                "app_uuid": self._app_uuid,
            }

            try:
                async with self._session.post(
                    URL_TOKEN,
                    data=auth_payload,
                    headers={"Authorization": AUTH_BASIC},
                    timeout=self._timeout,
                ) as resp:
                    if resp.status in (400, 401, 403):
                        body = await resp.text()
                        _LOGGER.error(
                            "Elica authentication rejected (HTTP %s): %s",
                            resp.status,
                            body[:200],
                        )
                        self._token = None
                        self._token_expires_at = None
                        raise ElicaAuthError(f"Authentication failed (HTTP {resp.status})")

                    if resp.status != 200:
                        body = await resp.text()
                        raise ElicaConnectionError(
                            f"Token endpoint returned HTTP {resp.status}: {body[:200]}"
                        )

                    result = await resp.json(content_type=None)
            except ElicaApiError:
                raise
            except (aiohttp.ClientError, asyncio.TimeoutError) as err:
                raise ElicaConnectionError(f"Error connecting to Elica auth endpoint: {err}") from err
            except Exception as err:
                raise ElicaConnectionError(f"Unexpected error decoding auth response: {err}") from err

            token = result.get("access_token") if isinstance(result, dict) else None
            if not token:
                self._token = None
                self._token_expires_at = None
                raise ElicaAuthError("Authentication response missing access_token")

            self._token = token
            expires_in = _safe_int(result.get("expires_in"))
            if expires_in and expires_in > _TOKEN_EXPIRY_MARGIN_SECONDS:
                self._token_expires_at = time.monotonic() + expires_in - _TOKEN_EXPIRY_MARGIN_SECONDS
            else:
                self._token_expires_at = None

            _LOGGER.debug("Authenticated with Elica cloud (expires_in=%s)", expires_in)
            return token

    async def _async_request(
        self,
        method: str,
        url: str,
        *,
        json_payload: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
        retry_auth: bool = True,
    ) -> Any:
        """Perform an authenticated API request with automatic 401 retry."""
        token = await self.async_authenticate()
        headers = {
            "Authorization": f"Bearer {token}",
            "App-Uuid": self._app_uuid,
        }

        try:
            async with self._session.request(
                method,
                url,
                json=json_payload,
                params=params,
                headers=headers,
                timeout=self._timeout,
            ) as resp:
                if resp.status == 401 and retry_auth:
                    _LOGGER.debug("Elica token expired (HTTP 401) on %s %s; refreshing and retrying", method, url)
                    await self.async_authenticate(force=True)
                    return await self._async_request(
                        method,
                        url,
                        json_payload=json_payload,
                        params=params,
                        retry_auth=False,
                    )

                if resp.status == 401:
                    raise ElicaAuthError("Unauthorized after token refresh")

                if not (200 <= resp.status < 300):
                    body = await resp.text()
                    raise ElicaConnectionError(
                        f"Elica API {method} {url} failed (HTTP {resp.status}): {body[:300]}"
                    )

                if resp.status == 204:
                    return None

                text = await resp.text()
                if not text.strip():
                    return None
                return json.loads(text)
        except ElicaApiError:
            raise
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise ElicaConnectionError(f"Error calling Elica API ({method} {url}): {err}") from err

    async def async_get_devices(self) -> dict[str, dict[str, Any]]:
        """Fetch all devices from the Elica cloud, indexed by device ID."""
        raw = await self._async_request("GET", URL_DEVICES)
        if raw is None:
            return {}
        items = raw if isinstance(raw, list) else [raw]

        devices: dict[str, dict[str, Any]] = {}
        for item in items:
            if not isinstance(item, dict) or not item.get("id"):
                continue
            normalized = _normalize_device(item)
            devices[str(normalized["id"])] = normalized

        return devices

    async def async_send_capabilities(
        self,
        device_id: str,
        capabilities: dict[str, int],
    ) -> None:
        """Send a capability update command to a specific hood."""
        payload = {
            "type": "Hood",
            "name": "capabilities",
            "async": True,
            "capabilities": capabilities,
        }
        _LOGGER.debug("Sending capabilities to %s: %s", device_id, capabilities)
        await self._async_request(
            "POST",
            f"{URL_DEVICES}/{device_id}/commands",
            json_payload=payload,
        )

    async def async_reset_filter(self, device_id: str, filter_id: int) -> None:
        """Reset a filter saturation counter on the Elica cloud."""
        _LOGGER.debug("Resetting filter %s on device %s", filter_id, device_id)
        await self._async_request(
            "POST",
            f"{URL_DEVICES}/{device_id}/resetFilter",
            params={"filterId": int(filter_id)},
        )
