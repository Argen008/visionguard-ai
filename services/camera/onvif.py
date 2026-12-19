"""ONVIF WS-Discovery wrapper. Returns only devices that actually responded."""

from __future__ import annotations

import logging
import socket
import uuid
from datetime import datetime, timezone
from typing import Any
from xml.etree import ElementTree as ET

logger = logging.getLogger(__name__)

WS_DISCOVERY_ADDR = ("239.255.255.250", 3702)
PROBE_TEMPLATE = """<?xml version="1.0" encoding="UTF-8"?>
<e:Envelope xmlns:e="http://www.w3.org/2003/05/soap-envelope"
            xmlns:w="http://schemas.xmlsoap.org/ws/2004/08/addressing"
            xmlns:d="http://schemas.xmlsoap.org/ws/2005/04/discovery"
            xmlns:dn="http://www.onvif.org/ver10/network/wsdl">
  <e:Header>
    <w:MessageID>uuid:{message_id}</w:MessageID>
    <w:To>urn:schemas-xmlsoap-org:ws:2005:04:discovery</w:To>
    <w:Action>http://schemas.xmlsoap.org/ws/2005/04/discovery/Probe</w:Action>
  </e:Header>
  <e:Body>
    <d:Probe>
      <d:Types>dn:NetworkVideoTransmitter</d:Types>
    </d:Probe>
  </e:Body>
</e:Envelope>
"""


def _parse_probe_match(payload: bytes, addr: tuple[str, int]) -> dict[str, Any] | None:
    try:
        root = ET.fromstring(payload)
    except ET.ParseError:
        return None
    xaddrs = None
    scopes = ""
    for elem in root.iter():
        tag = elem.tag.split("}")[-1]
        if tag == "XAddrs" and elem.text:
            xaddrs = elem.text.strip().split()[0]
        if tag == "Scopes" and elem.text:
            scopes = elem.text
    host = addr[0]
    port = 80
    manufacturer = None
    model = None
    if xaddrs:
        # xaddr like http://192.168.1.64:80/onvif/device_service
        try:
            without_scheme = xaddrs.split("://", 1)[-1]
            host_port = without_scheme.split("/", 1)[0]
            if ":" in host_port:
                host, port_s = host_port.rsplit(":", 1)
                port = int(port_s)
            else:
                host = host_port
        except (ValueError, IndexError):
            host = addr[0]
    for token in scopes.split():
        lower = token.lower()
        if "hardware/" in lower:
            model = token.rsplit("/", 1)[-1]
        if "name/" in lower:
            manufacturer = token.rsplit("/", 1)[-1]
    return {
        "host": host,
        "onvif_port": port,
        "manufacturer": manufacturer,
        "model": model,
        "xaddr": xaddrs,
    }


class OnvifDiscovery:
    """UDP WS-Discovery. Never fabricates devices."""

    def discover(self, timeout_seconds: float = 5.0, network_cidr: str | None = None) -> list[dict[str, Any]]:
        message = PROBE_TEMPLATE.format(message_id=uuid.uuid4()).encode("utf-8")
        found: dict[str, dict[str, Any]] = {}
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
        try:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.settimeout(timeout_seconds)
            sock.sendto(message, WS_DISCOVERY_ADDR)
            deadline = datetime.now(timezone.utc).timestamp() + timeout_seconds
            while datetime.now(timezone.utc).timestamp() < deadline:
                remaining = deadline - datetime.now(timezone.utc).timestamp()
                if remaining <= 0:
                    break
                sock.settimeout(remaining)
                try:
                    data, addr = sock.recvfrom(65535)
                except socket.timeout:
                    break
                except OSError as exc:
                    logger.info("ONVIF discovery socket error: %s", exc)
                    break
                parsed = _parse_probe_match(data, addr)
                if parsed is None:
                    continue
                if network_cidr and not _in_cidr(parsed["host"], network_cidr):
                    continue
                found[parsed["host"]] = parsed
        finally:
            sock.close()
        return list(found.values())


def _in_cidr(host: str, cidr: str) -> bool:
    try:
        import ipaddress

        return ipaddress.ip_address(host) in ipaddress.ip_network(cidr, strict=False)
    except ValueError:
        return True


def try_onvif_rtsp_uri(host: str, port: int, username: str, password: str) -> str | None:
    """Best-effort ONVIF GetStreamUri. Returns None if the device does not answer."""
    try:
        from onvif import ONVIFCamera  # type: ignore
    except ImportError:
        logger.info("onvif-zeep is not installed; skipping GetStreamUri")
        return None
    try:
        cam = ONVIFCamera(host, port, username, password)
        media = cam.create_media_service()
        profiles = media.GetProfiles()
        if not profiles:
            return None
        token = profiles[0].token
        req = media.create_type("GetStreamUri")
        req.ProfileToken = token
        req.StreamSetup = {"Stream": "RTP-Unicast", "Transport": {"Protocol": "RTSP"}}
        uri = media.GetStreamUri(req)
        return getattr(uri, "Uri", None)
    except Exception as exc:  # noqa: BLE001 — device errors must not leak credentials
        logger.info("ONVIF GetStreamUri failed for host %s: %s", host, type(exc).__name__)
        return None
