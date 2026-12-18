"""Secure, streaming downloader for the official OFAC SDN.XML publication."""

from __future__ import annotations

import hashlib
import math
import tempfile
from collections.abc import AsyncIterator, Iterable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urljoin

import httpx

DEFAULT_OFAC_SDN_URL = (
    "https://sanctionslistservice.ofac.treas.gov/"
    "api/PublicationPreview/exports/SDN.XML"
)
DEFAULT_ALLOWED_HOSTS = frozenset({
    "sanctionslistservice.ofac.treas.gov",
    "wc2h-sls-prod-public-published.s3.us-gov-west-1.amazonaws.com",
})
MAX_SIZE_BYTES = 67_108_864  # 64 MiB
MAX_REDIRECTS = 10
REDIRECT_STATUS_CODES = frozenset({301, 302, 303, 307, 308})
CHUNK_SIZE_BYTES = 8192


@dataclass(frozen=True)
class DownloadResult:
    """Metadata and temporary path for a successfully downloaded publication."""

    path: Path
    sha256: str
    bytes_written: int
    content_length: int | None = None


class SanctionsDownloadError(Exception):
    """Raised when the OFAC publication cannot be safely downloaded."""

    def __init__(self, message: str, cause: Exception | None = None) -> None:
        super().__init__(message)
        self.cause = cause


def _normalize_allowed_hosts(hosts: Iterable[str]) -> frozenset[str]:
    if isinstance(hosts, str):
        raise SanctionsDownloadError("Allowed hosts must be an iterable of hostnames")
    normalized: set[str] = set()
    for host in hosts:
        if not isinstance(host, str):
            raise SanctionsDownloadError("Allowed host entries must be strings")
        value = host.strip().lower().rstrip(".")
        if not value or "*" in value or "/" in value or ":" in value:
            raise SanctionsDownloadError(f"Invalid allowed hostname: {host!r}")
        normalized.add(value)
    if not normalized:
        raise SanctionsDownloadError("The allowed-host list cannot be empty")
    return frozenset(normalized)


def _validate_url(url: str, allowed_hosts: frozenset[str]) -> httpx.URL:
    """Parse and validate an HTTPS URL before any network request is made."""
    try:
        parsed = httpx.URL(url)
    except (httpx.InvalidURL, TypeError, ValueError) as exc:
        raise SanctionsDownloadError(f"Invalid download URL: {url!r}", exc) from exc

    if parsed.scheme != "https":
        raise SanctionsDownloadError(f"URL must use HTTPS: {url!r}")
    if not parsed.host:
        raise SanctionsDownloadError(f"URL has no hostname: {url!r}")
    if parsed.username or parsed.password:
        raise SanctionsDownloadError("Credentials are not allowed in download URLs")
    if parsed.port not in (None, 443):
        raise SanctionsDownloadError("Only the default HTTPS port is allowed")

    host = parsed.host.lower().rstrip(".")
    if host not in allowed_hosts:
        raise SanctionsDownloadError(
            f"Host {host!r} is not allowlisted; allowed hosts: {sorted(allowed_hosts)}"
        )
    return parsed


def _resolve_and_validate_redirect(
    current_url: httpx.URL,
    location: str,
    allowed_hosts: frozenset[str],
) -> httpx.URL:
    location = location.strip()
    if not location:
        raise SanctionsDownloadError("Redirect response has an empty Location header")
    try:
        resolved = httpx.URL(urljoin(str(current_url), location))
    except (httpx.InvalidURL, TypeError, ValueError) as exc:
        raise SanctionsDownloadError(
            "Redirect contains an invalid Location URL", exc
        ) from exc
    return _validate_url(str(resolved), allowed_hosts)


def _parse_content_length(value: str | None) -> int | None:
    """Parse a non-negative decimal Content-Length; absent headers are allowed."""
    if value is None:
        return None
    candidate = value.strip()
    if not candidate or not candidate.isascii() or not candidate.isdecimal():
        raise SanctionsDownloadError(f"Malformed Content-Length header: {value!r}")
    return int(candidate)


async def _download_to_file(
    *,
    initial_url: httpx.URL,
    allowed_hosts: frozenset[str],
    temp_path: Path,
    final_path: Path,
    max_size_bytes: int,
    timeout_seconds: float,
) -> DownloadResult:
    """Perform the network operation and return only after a complete download."""
    headers = {
        "User-Agent": (
            "ChainShield-AI/Phase3 "
            "(https://github.com/Papasiko/ChainShield-AI)"
        ),
        "Accept-Encoding": "identity",
    }
    current_url = initial_url
    redirect_count = 0

    try:
        async with httpx.AsyncClient(
            headers=headers,
            timeout=timeout_seconds,
            limits=httpx.Limits(max_connections=10),
            follow_redirects=False,
        ) as client:
            while True:
                async with client.stream("GET", str(current_url)) as response:
                    # Handle redirects before raise_for_status(): HTTPX treats 3xx
                    # responses as non-success responses when raise_for_status() runs.
                    if response.status_code in REDIRECT_STATUS_CODES:
                        if redirect_count >= MAX_REDIRECTS:
                            raise SanctionsDownloadError(
                                f"Redirect chain exceeded {MAX_REDIRECTS} redirects"
                            )
                        location = response.headers.get("location")
                        if location is None:
                            raise SanctionsDownloadError(
                                "Redirect response "
                                f"{response.status_code} has no Location header"
                            )
                        next_url = _resolve_and_validate_redirect(
                            current_url, location, allowed_hosts
                        )
                        redirect_count += 1
                        current_url = next_url
                        continue

                    response.raise_for_status()

                    # Content-Length describes the encoded HTTP representation,
                    # while aiter_bytes() yields decoded content. Since this
                    # downloader hashes and stores the XML representation and
                    # compares its byte count with Content-Length, accept only
                    # identity encoding. The request already advertises
                    # Accept-Encoding: identity; enforce it on the response too.
                    content_encoding = response.headers.get("content-encoding")
                    if (
                        content_encoding is not None
                        and content_encoding.strip().lower() not in {"", "identity"}
                    ):
                        raise SanctionsDownloadError(
                            "Unsupported Content-Encoding: "
                            f"{content_encoding!r}; expected identity encoding"
                        )

                    content_length = _parse_content_length(
                        response.headers.get("content-length")
                    )
                    if content_length is not None and content_length > max_size_bytes:
                        raise SanctionsDownloadError(
                            "Declared Content-Length "
                            f"{content_length} exceeds limit {max_size_bytes}"
                        )

                    actual_size = 0
                    digest = hashlib.sha256()
                    with temp_path.open("wb") as output:
                        async for chunk in response.aiter_bytes(
                            chunk_size=CHUNK_SIZE_BYTES
                        ):
                            new_size = actual_size + len(chunk)
                            if new_size > max_size_bytes:
                                raise SanctionsDownloadError(
                                    f"Download exceeds the {max_size_bytes}-byte limit"
                                )
                            output.write(chunk)
                            digest.update(chunk)
                            actual_size = new_size

                    if content_length is not None and actual_size != content_length:
                        raise SanctionsDownloadError(
                            "Downloaded body length does not match Content-Length "
                            f"(received {actual_size}, declared {content_length})"
                        )

                    temp_path.replace(final_path)
                    return DownloadResult(
                        path=final_path,
                        sha256=digest.hexdigest(),
                        bytes_written=actual_size,
                        content_length=content_length,
                    )

    except SanctionsDownloadError:
        raise
    except httpx.HTTPStatusError as exc:
        error = SanctionsDownloadError(
            f"OFAC server returned an HTTP error: {exc}", exc
        )
        raise error from exc
    except httpx.TimeoutException as exc:
        error = SanctionsDownloadError(
            f"Timed out while downloading OFAC SDN.XML: {exc}", exc
        )
        raise error from exc
    except httpx.RequestError as exc:
        # RequestError covers NetworkError, ProtocolError, and other request failures.
        error = SanctionsDownloadError(
            "HTTP request failed while downloading OFAC SDN.XML: "
            f"{exc}",
            exc,
        )
        raise error from exc
    except OSError as exc:
        error = SanctionsDownloadError(f"Temporary file operation failed: {exc}", exc)
        raise error from exc


@asynccontextmanager
async def download_ofac_xml_streaming(
    url: str = DEFAULT_OFAC_SDN_URL,
    max_size_bytes: int = MAX_SIZE_BYTES,
    timeout_seconds: float = 60.0,
    allowed_hosts: frozenset[str] | None = None,
) -> AsyncIterator[DownloadResult]:
    """Download OFAC SDN.XML into a temporary file for the lifetime of the context.

    The returned file exists only inside the caller's ``async with`` block. All
    caller-side exceptions propagate unchanged, and the temporary directory is
    removed automatically on normal exit or exceptional exit.
    """
    effective_hosts = _normalize_allowed_hosts(
        DEFAULT_ALLOWED_HOSTS if allowed_hosts is None else allowed_hosts
    )
    initial_url = _validate_url(url, effective_hosts)

    if isinstance(max_size_bytes, bool) or not isinstance(max_size_bytes, int):
        raise SanctionsDownloadError("max_size_bytes must be a positive integer")
    if max_size_bytes <= 0:
        raise SanctionsDownloadError("max_size_bytes must be a positive integer")
    if (
        isinstance(timeout_seconds, bool)
        or not isinstance(timeout_seconds, (int, float))
        or not math.isfinite(timeout_seconds)
        or timeout_seconds <= 0
    ):
        raise SanctionsDownloadError("timeout_seconds must be a positive finite number")

    # The yield is intentionally outside _download_to_file's exception handlers.
    # Exceptions raised by the caller therefore cannot be wrapped as download errors.
    with tempfile.TemporaryDirectory(prefix="chainshield-ofac-") as temp_dir:
        directory = Path(temp_dir)
        result = await _download_to_file(
            initial_url=initial_url,
            allowed_hosts=effective_hosts,
            temp_path=directory / "SDN.XML.part",
            final_path=directory / "SDN.XML",
            max_size_bytes=max_size_bytes,
            timeout_seconds=timeout_seconds,
        )
        yield result
