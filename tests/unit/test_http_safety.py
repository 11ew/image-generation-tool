"""HTTP response caps and safe image URL handling."""
from __future__ import annotations

import ipaddress
from base64 import b64encode

import pytest

import server as S
from unit.test_image_inspection import _make_png


class TestDownloadUrlSafety:
    @pytest.mark.parametrize("url", [
        "file:///etc/passwd",
        "ftp://example.com/image.png",
        "https:///missing-host.png",
    ])
    def test_rejects_invalid_download_url(self, url):
        with pytest.raises(S.ImageSaveError):
            S._assert_download_url_safe(url)

    @pytest.mark.parametrize("url", [
        "http://127.0.0.1/image.png",
        "http://[::1]/image.png",
        "http://10.0.0.5/image.png",
        "http://169.254.1.2/image.png",
        "http://[::ffff:127.0.0.1]/image.png",
    ])
    def test_rejects_restricted_ip_literal(self, url):
        with pytest.raises(S.ImageSaveError):
            S._assert_download_url_safe(url)

    @pytest.mark.parametrize("address_text", [
        "127.0.0.1",
        "10.1.2.3",
        "169.254.1.1",
        "::1",
        "::ffff:127.0.0.1",
    ])
    def test_blocks_private_or_local_addresses(self, address_text):
        assert S._ip_is_blocked(ipaddress.ip_address(address_text)) is True

    def test_public_address_allowed_by_ip_check(self):
        assert S._ip_is_blocked(ipaddress.ip_address("93.184.216.34")) is False

    @pytest.mark.asyncio
    async def test_data_url_image_is_saved_without_remote_fetch(self, tmp_path):
        png_bytes = _make_png(64, 64)
        data_url = "data:image/png;base64," + b64encode(png_bytes).decode("ascii")

        saved_path, actual_size, size_bytes = await S._save_image_url(
            data_url,
            S._SAVE_ROOT,
            "data_url_smoke_test",
        )

        assert saved_path.is_file()
        assert actual_size == (64, 64)
        assert size_bytes == len(png_bytes)


class TestMultipartExpansion:
    @pytest.mark.asyncio
    async def test_repeated_file_fields_are_expanded(self, monkeypatch):
        captured_files: list[tuple[str, tuple[str, bytes, str]]] = []
        captured_fields: dict[str, str] = {}

        class FakeResponse:
            status_code = 200
            headers = {"content-length": "11"}

            async def __aenter__(self):
                return self

            async def __aexit__(self, exc_type, exc, tb):
                return None

            async def aiter_bytes(self):
                yield b'{"ok":true}'

        class FakeClient:
            def stream(self, method, url, **kwargs):
                assert method == "POST"
                assert url == "https://example.invalid/v1/images/edits"
                captured_files.extend(kwargs["files"])
                captured_fields.update(kwargs["data"])
                return FakeResponse()

        monkeypatch.setattr(S, "_get_http_client", lambda: FakeClient())
        monkeypatch.setattr("micu_image_mcp.http_client._get_http_client", lambda: FakeClient())

        endpoint = S.Endpoint(
            url="https://example.invalid/v1/images/edits",
            multipart={
                "model": "gpt-image-2",
                "prompt": "combine",
                "image[]": [
                    ("a.png", b"a", "image/png"),
                    ("b.png", b"b", "image/png"),
                ],
            },
        )

        status, response_text, _headers = await S._call_endpoint(endpoint, "sk-test")

        assert status == 200
        assert response_text == '{"ok":true}'
        assert captured_fields == {"model": "gpt-image-2", "prompt": "combine"}
        assert captured_files == [
            ("image[]", ("a.png", b"a", "image/png")),
            ("image[]", ("b.png", b"b", "image/png")),
        ]


class TestResponseCap:
    @pytest.mark.asyncio
    async def test_call_endpoint_rejects_large_content_length(self, monkeypatch):
        class FakeResponse:
            status_code = 200
            headers = {"content-length": str(S.MAX_RESPONSE_BYTES + 1)}

            async def __aenter__(self):
                return self

            async def __aexit__(self, exc_type, exc, tb):
                return None

            async def aiter_bytes(self):
                yield b"{}"

        class FakeClient:
            def stream(self, *args, **kwargs):
                return FakeResponse()

        monkeypatch.setattr("micu_image_mcp.http_client._get_http_client", lambda: FakeClient())

        endpoint = S.Endpoint(url="https://example.invalid/v1/images/generations", json_body={"prompt": "x"})
        status, response_text, _headers = await S._call_endpoint(endpoint, "sk-test")

        assert status == 413
        assert "Content-Length" in response_text
