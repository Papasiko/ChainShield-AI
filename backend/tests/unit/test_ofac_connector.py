"""Focused tests for the secure OFAC SDN.XML downloader."""

from __future__ import annotations

import gzip
import hashlib
from collections.abc import Callable
from pathlib import Path

import httpx
import pytest

from app.ingesters import ofac_sdn_connector as connector

_REAL_ASYNC_CLIENT = httpx.AsyncClient
TEST_HOST = "ofac.test"
TEST_URL = f"https://{TEST_HOST}/SDN.XML"
TEST_HOSTS = frozenset({TEST_HOST})


def install_transport(
    monkeypatch: pytest.MonkeyPatch,
    handler: Callable[[httpx.Request], httpx.Response],
) -> list[str]:
    """Install an in-memory HTTP transport and return requested URLs."""
    requested_urls: list[str] = []

    def recording_handler(request: httpx.Request) -> httpx.Response:
        requested_urls.append(str(request.url))
        return handler(request)

    def client_factory(**kwargs: object) -> httpx.AsyncClient:
        return _REAL_ASYNC_CLIENT(
            transport=httpx.MockTransport(recording_handler),
            **kwargs,
        )

    monkeypatch.setattr(connector.httpx, "AsyncClient", client_factory)
    return requested_urls


def make_response(
    request: httpx.Request,
    *,
    status: int = 200,
    body: bytes = b"",
    headers: dict[str, str] | None = None,
) -> httpx.Response:
    """Create a response without automatically adding Content-Length."""
    return httpx.Response(
        status_code=status,
        headers=headers or {},
        stream=httpx.ByteStream(body),
        request=request,
    )


@pytest.mark.asyncio
async def test_downloads_body_hash_and_metadata(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    body = b"<sdnList>example</sdnList>"

    def handler(request: httpx.Request) -> httpx.Response:
        return make_response(
            request,
            body=body,
            headers={"Content-Length": str(len(body))},
        )

    install_transport(monkeypatch, handler)

    async with connector.download_ofac_xml_streaming(
        TEST_URL, allowed_hosts=TEST_HOSTS
    ) as result:
        assert result.path.is_file()
        assert result.path.read_bytes() == body
        assert result.bytes_written == len(body)
        assert result.content_length == len(body)
        assert result.sha256 == hashlib.sha256(body).hexdigest()
        downloaded_path = result.path

    assert not downloaded_path.exists()
    assert not downloaded_path.parent.exists()


@pytest.mark.asyncio
async def test_rejects_non_https_before_network(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[bool] = []

    def factory(**kwargs: object) -> httpx.AsyncClient:
        calls.append(True)
        return _REAL_ASYNC_CLIENT(**kwargs)

    monkeypatch.setattr(connector.httpx, "AsyncClient", factory)

    with pytest.raises(connector.SanctionsDownloadError, match="HTTPS"):
        async with connector.download_ofac_xml_streaming(
            f"http://{TEST_HOST}/SDN.XML", allowed_hosts=TEST_HOSTS
        ):
            pass

    assert calls == []


@pytest.mark.asyncio
async def test_rejects_unallowlisted_initial_host_before_network(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[bool] = []

    def factory(**kwargs: object) -> httpx.AsyncClient:
        calls.append(True)
        return _REAL_ASYNC_CLIENT(**kwargs)

    monkeypatch.setattr(connector.httpx, "AsyncClient", factory)

    with pytest.raises(connector.SanctionsDownloadError, match="not allowlisted"):
        async with connector.download_ofac_xml_streaming(
            "https://evil.test/file", allowed_hosts=TEST_HOSTS
        ):
            pass

    assert calls == []


@pytest.mark.asyncio
async def test_allowed_hosts_parameter_is_used(monkeypatch: pytest.MonkeyPatch) -> None:
    body = b"ok"
    install_transport(
        monkeypatch,
        lambda request: make_response(request, body=body),
    )

    async with connector.download_ofac_xml_streaming(
        TEST_URL, allowed_hosts=TEST_HOSTS
    ) as result:
        assert result.path.read_bytes() == body


@pytest.mark.asyncio
async def test_follows_relative_redirect_and_validates_each_hop(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    body = b"xml"

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/SDN.XML":
            return make_response(
                request, status=302, headers={"Location": "./redirected.xml"}
            )
        if request.url.path == "/redirected.xml":
            return make_response(
                request, status=307, headers={"Location": "/final.xml"}
            )
        return make_response(request, body=body)

    requested = install_transport(monkeypatch, handler)

    async with connector.download_ofac_xml_streaming(
        TEST_URL, allowed_hosts=TEST_HOSTS
    ) as result:
        assert result.path.read_bytes() == body

    assert requested == [
        TEST_URL,
        f"https://{TEST_HOST}/redirected.xml",
        f"https://{TEST_HOST}/final.xml",
    ]


@pytest.mark.asyncio
async def test_rejects_non_https_redirect_before_requesting_target(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return make_response(
            request,
            status=302,
            headers={"Location": "http://evil.test/file"},
        )

    requested = install_transport(monkeypatch, handler)

    with pytest.raises(connector.SanctionsDownloadError, match="HTTPS"):
        async with connector.download_ofac_xml_streaming(
            TEST_URL, allowed_hosts=TEST_HOSTS
        ):
            pass

    assert requested == [TEST_URL]


@pytest.mark.asyncio
async def test_rejects_unallowlisted_redirect_before_requesting_target(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return make_response(
            request,
            status=302,
            headers={"Location": "https://evil.test/file"},
        )

    requested = install_transport(monkeypatch, handler)

    with pytest.raises(connector.SanctionsDownloadError, match="not allowlisted"):
        async with connector.download_ofac_xml_streaming(
            TEST_URL, allowed_hosts=TEST_HOSTS
        ):
            pass

    assert requested == [TEST_URL]


@pytest.mark.asyncio
async def test_missing_redirect_location_is_rejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    install_transport(
        monkeypatch,
        lambda request: make_response(request, status=301),
    )

    with pytest.raises(connector.SanctionsDownloadError, match="no Location"):
        async with connector.download_ofac_xml_streaming(
            TEST_URL, allowed_hosts=TEST_HOSTS
        ):
            pass


@pytest.mark.asyncio
async def test_maximum_redirect_count_is_enforced(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return make_response(
            request,
            status=302,
            headers={"Location": "/next"},
        )

    requested = install_transport(monkeypatch, handler)

    with pytest.raises(connector.SanctionsDownloadError, match="exceeded"):
        async with connector.download_ofac_xml_streaming(
            TEST_URL, allowed_hosts=TEST_HOSTS
        ):
            pass

    assert len(requested) == connector.MAX_REDIRECTS + 1


@pytest.mark.asyncio
async def test_missing_content_length_is_supported(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    body = b"body-without-length"
    install_transport(
        monkeypatch,
        lambda request: make_response(request, body=body),
    )

    async with connector.download_ofac_xml_streaming(
        TEST_URL, allowed_hosts=TEST_HOSTS
    ) as result:
        assert result.content_length is None
        assert result.bytes_written == len(body)
        assert result.path.read_bytes() == body


@pytest.mark.parametrize("value", ["", "abc", "-1", "+1", "1.5", "1_0"])
@pytest.mark.asyncio
async def test_malformed_content_length_is_rejected(
    monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    install_transport(
        monkeypatch,
        lambda request: make_response(
            request, body=b"x", headers={"Content-Length": value}
        ),
    )

    with pytest.raises(connector.SanctionsDownloadError, match="Content-Length"):
        async with connector.download_ofac_xml_streaming(
            TEST_URL, allowed_hosts=TEST_HOSTS
        ):
            pass


@pytest.mark.asyncio
async def test_non_identity_content_encoding_is_rejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    compressed_body = gzip.compress(b"<sdnList />")
    install_transport(
        monkeypatch,
        lambda request: make_response(
            request,
            body=compressed_body,
            headers={
                "Content-Encoding": "gzip",
                "Content-Length": str(len(compressed_body)),
            },
        ),
    )

    with pytest.raises(connector.SanctionsDownloadError, match="Unsupported Content-Encoding"):
        async with connector.download_ofac_xml_streaming(
            TEST_URL, allowed_hosts=TEST_HOSTS
        ):
            pass


@pytest.mark.asyncio
async def test_declared_content_length_over_limit_is_rejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    install_transport(
        monkeypatch,
        lambda request: make_response(
            request, body=b"x", headers={"Content-Length": "9"}
        ),
    )

    with pytest.raises(connector.SanctionsDownloadError, match="exceeds limit"):
        async with connector.download_ofac_xml_streaming(
            TEST_URL, max_size_bytes=8, allowed_hosts=TEST_HOSTS
        ):
            pass


@pytest.mark.asyncio
@pytest.mark.parametrize("declared", [3, 5])
async def test_body_length_must_match_content_length(
    monkeypatch: pytest.MonkeyPatch, declared: int
) -> None:
    body = b"four"
    install_transport(
        monkeypatch,
        lambda request: make_response(
            request,
            body=body,
            headers={"Content-Length": str(declared)},
        ),
    )

    with pytest.raises(connector.SanctionsDownloadError, match="does not match"):
        async with connector.download_ofac_xml_streaming(
            TEST_URL, allowed_hosts=TEST_HOSTS
        ):
            pass


@pytest.mark.parametrize(
    ("body", "limit", "should_succeed"),
    [(b"12345678", 8, True), (b"123456789", 8, False)],
)
@pytest.mark.asyncio
async def test_size_limit_boundary(
    monkeypatch: pytest.MonkeyPatch,
    body: bytes,
    limit: int,
    should_succeed: bool,
) -> None:
    install_transport(
        monkeypatch,
        lambda request: make_response(request, body=body),
    )

    if should_succeed:
        async with connector.download_ofac_xml_streaming(
            TEST_URL, max_size_bytes=limit, allowed_hosts=TEST_HOSTS
        ) as result:
            assert result.path.read_bytes() == body
    else:
        with pytest.raises(connector.SanctionsDownloadError, match="exceeds"):
            async with connector.download_ofac_xml_streaming(
                TEST_URL, max_size_bytes=limit, allowed_hosts=TEST_HOSTS
            ):
                pass


@pytest.mark.asyncio
async def test_caller_exception_propagates_unchanged_and_file_is_cleaned(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    install_transport(
        monkeypatch,
        lambda request: make_response(request, body=b"xml"),
    )

    saved_path: Path | None = None
    with pytest.raises(ValueError, match="parser failed"):
        async with connector.download_ofac_xml_streaming(
            TEST_URL, allowed_hosts=TEST_HOSTS
        ) as result:
            saved_path = result.path
            raise ValueError("parser failed")

    assert saved_path is not None
    assert not saved_path.exists()
    assert not saved_path.parent.exists()


@pytest.mark.asyncio
async def test_two_downloads_use_distinct_temporary_directories(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    install_transport(
        monkeypatch,
        lambda request: make_response(request, body=b"xml"),
    )

    async with connector.download_ofac_xml_streaming(
        TEST_URL, allowed_hosts=TEST_HOSTS
    ) as first:
        first_directory = first.path.parent

    async with connector.download_ofac_xml_streaming(
        TEST_URL, allowed_hosts=TEST_HOSTS
    ) as second:
        second_directory = second.path.parent

    assert first_directory != second_directory
    assert not first_directory.exists()
    assert not second_directory.exists()


@pytest.mark.asyncio
async def test_http_status_error_is_wrapped_and_chained(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    install_transport(
        monkeypatch,
        lambda request: make_response(request, status=404),
    )

    with pytest.raises(connector.SanctionsDownloadError) as captured:
        async with connector.download_ofac_xml_streaming(
            TEST_URL, allowed_hosts=TEST_HOSTS
        ):
            pass

    assert isinstance(captured.value.__cause__, httpx.HTTPStatusError)
