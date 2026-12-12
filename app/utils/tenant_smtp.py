"""Outgoing SMTP for a company's own mailbox: endpoint guard and a hardened sender (owner 2026-12-12).

A company enters its own SMTP server, so the server name is untrusted input. Two protections:

* **Endpoint guard.** Only ports 25, 465, 587 and 2525; the name must resolve, and EVERY address it resolves to must
  be a public internet address (no loopback, private, link-local such as the cloud metadata address 169.254.169.254,
  carrier-grade NAT, multicast or reserved ranges, and no IPv4 hidden inside IPv6). The connection is then made to the
  address that was checked, not to the name again, so a DNS answer cannot change between the check and the connection.
* **Verified TLS.** STARTTLS and SSL/TLS use the default context: certificate chain and host name are verified against
  the name the company entered. There is no plain-text option.
"""
from __future__ import annotations

import ipaddress
import re
import smtplib
import socket
import ssl
from dataclasses import dataclass
from email.message import EmailMessage

ALLOWED_PORTS = (25, 465, 587, 2525)
ENCRYPTIONS = ("starttls", "ssl")
_HOST_RE = re.compile(r"^(?=.{1,253}$)([A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?)(\.[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$")
_TIMEOUT = 15


class SmtpEndpointRefused(ValueError):
    """The server name or port cannot be used. The message is safe to show the admin."""


@dataclass(frozen=True)
class MailboxConnection:
    host: str
    port: int
    username: str
    password: str
    encryption: str  # starttls | ssl


def _public(ip: ipaddress._BaseAddress) -> bool:
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    if isinstance(ip, ipaddress.IPv6Address) and (ip.sixtofour is not None or ip.teredo is not None):
        return False  # tunnels that can carry an internal IPv4 address
    return ip.is_global and not ip.is_multicast


def resolve_public_addresses(host: str, port: int) -> list[str]:
    """Validate the endpoint and return its checked addresses. Raises SmtpEndpointRefused."""
    host = (host or "").strip().rstrip(".")
    if int(port) not in ALLOWED_PORTS:
        raise SmtpEndpointRefused("SMTP port must be 25, 465, 587 or 2525.")
    try:
        ipaddress.ip_address(host)
        raise SmtpEndpointRefused("Enter the SMTP server name (for example smtp.example.com), not an IP address.")
    except ValueError as exc:
        if isinstance(exc, SmtpEndpointRefused):
            raise
    if not _HOST_RE.match(host):
        raise SmtpEndpointRefused("SMTP server must be a full server name such as smtp.example.com.")
    try:
        infos = socket.getaddrinfo(host, int(port), type=socket.SOCK_STREAM)
    except OSError:
        raise SmtpEndpointRefused(f"Could not find the server {host}. Check the spelling.") from None
    addresses: list[str] = []
    for info in infos:
        text = info[4][0].split("%")[0]
        if not _public(ipaddress.ip_address(text)):
            raise SmtpEndpointRefused("This server name points to a private or internal network address, which is not allowed.")
        if text not in addresses:
            addresses.append(text)
    if not addresses:
        raise SmtpEndpointRefused(f"Could not find the server {host}. Check the spelling.")
    return addresses


def _open(connection: MailboxConnection) -> smtplib.SMTP:
    """Connect to a checked address; verify TLS against the entered name. Caller closes."""
    context = ssl.create_default_context()  # verifies certificate chain and host name
    last: Exception | None = None
    for address in resolve_public_addresses(connection.host, connection.port):
        client = smtplib.SMTP_SSL(timeout=_TIMEOUT, context=context) if connection.encryption == "ssl" else smtplib.SMTP(timeout=_TIMEOUT)
        client._host = connection.host  # the name used for certificate checking (the socket goes to the checked address)
        try:
            client.connect(address, connection.port)
            if connection.encryption == "starttls":
                client.ehlo()
                client.starttls(context=context)
                client.ehlo()
            client.login(connection.username, connection.password)
            return client
        except (OSError, smtplib.SMTPConnectError, smtplib.SMTPServerDisconnected) as exc:
            last = exc
            try:
                client.close()
            except Exception:
                pass
            if isinstance(exc, ssl.SSLError):
                raise
    raise last or OSError("no address")


def send(connection: MailboxConnection, message: EmailMessage) -> None:
    """Log in and send one message. Raises smtplib/ssl/OSError errors; the caller maps them to plain words."""
    client = _open(connection)
    try:
        client.send_message(message)
    finally:
        try:
            client.quit()
        except Exception:
            pass
