"""RTSP URL templates for Hikvision, Dahua, ONVIF, and generic DVR/NVR streams."""

from __future__ import annotations

from urllib.parse import quote, urlparse, urlunparse

from shared.models.enums import CameraVendor, StreamProfile


def _auth_prefix(username: str | None, password: str | None) -> str:
    if not username:
        return ""
    user = quote(username, safe="")
    if password is None:
        return f"{user}@"
    return f"{user}:{quote(password, safe='')}@"


def hikvision_path(channel: int, profile: StreamProfile | str) -> str:
    """Hikvision: channel N main = N01, sub = N02."""
    stream = "01" if str(profile) in {StreamProfile.MAIN, "main"} else "02"
    return f"/Streaming/Channels/{int(channel)}{stream}"


def dahua_path(channel: int, profile: StreamProfile | str) -> str:
    """Dahua: subtype 0 = main, subtype 1 = sub."""
    subtype = 0 if str(profile) in {StreamProfile.MAIN, "main"} else 1
    return f"/cam/realmonitor?channel={int(channel)}&subtype={subtype}"


def generic_onvif_path(profile: StreamProfile | str) -> str:
    if str(profile) in {StreamProfile.MAIN, "main"}:
        return "/onvif/media/main"
    return "/onvif/media/sub"


def build_rtsp_url(
    *,
    vendor: CameraVendor | str,
    host: str,
    rtsp_port: int = 554,
    username: str | None = None,
    password: str | None = None,
    channel: int | None = None,
    stream_profile: StreamProfile | str = StreamProfile.SUB,
    rtsp_path: str | None = None,
) -> str:
    """Build an RTSP URL. The result contains credentials and must never be logged raw."""
    vendor_value = CameraVendor(vendor) if not isinstance(vendor, CameraVendor) else vendor
    channel_no = channel or 1
    if rtsp_path:
        path = rtsp_path if rtsp_path.startswith("/") else f"/{rtsp_path}"
    elif vendor_value == CameraVendor.HIKVISION:
        path = hikvision_path(channel_no, stream_profile)
    elif vendor_value == CameraVendor.DAHUA:
        path = dahua_path(channel_no, stream_profile)
    elif vendor_value == CameraVendor.ONVIF:
        path = generic_onvif_path(stream_profile)
    else:
        path = rtsp_path or "/"
        if not path.startswith("/"):
            path = f"/{path}"
    auth = _auth_prefix(username, password)
    return f"rtsp://{auth}{host}:{int(rtsp_port)}{path}"


def mask_rtsp_url(url: str) -> str:
    """Replace password (and optionally username) in an RTSP URL for logs."""
    parsed = urlparse(url)
    if parsed.password is None and parsed.username is None:
        return url
    host = parsed.hostname or ""
    if parsed.port:
        host = f"{host}:{parsed.port}"
    user = parsed.username or ""
    if parsed.password is not None:
        netloc = f"{user}:***@{host}" if user else f"***@{host}"
    elif user:
        netloc = f"{user}@{host}"
    else:
        netloc = host
    return urlunparse(
        (parsed.scheme, netloc, parsed.path, parsed.params, parsed.query, parsed.fragment)
    )


def mask_secrets(text: str, secrets: list[str | None]) -> str:
    masked = text
    for secret in secrets:
        if secret:
            masked = masked.replace(secret, "***")
    return masked
