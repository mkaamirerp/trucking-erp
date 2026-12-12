"""Company SMTP endpoint guard, verified TLS, header safety and actor round-trip (owner 2026-12-12). No database, no network:
DNS and the SMTP library are fakes, so this file runs in demo mode too."""
from __future__ import annotations

import json
import smtplib
import socket
import ssl
from types import SimpleNamespace

import pytest

from app.services import company_email_settings as svc
from app.services import tenant_email as te
from app.utils import tenant_smtp

HOSTS = {"smtp.alpha.test": "8.8.8.8", "smtp.beta.test": "8.8.4.4"}


def _dns(getaddrinfo):
    """A stand-in for the socket module seen only by tenant_smtp."""
    return SimpleNamespace(getaddrinfo=getaddrinfo, SOCK_STREAM=socket.SOCK_STREAM, AF_INET=socket.AF_INET, gaierror=socket.gaierror)


class FakeSMTP:
    def __init__(self, host=None, port=None, timeout=None, context=None, **_):
        self.context, self._host = context, host

    def connect(self, host, port=0):
        self.address, self.port = host, port

    def ehlo(self):
        pass

    def starttls(self, context=None):
        self.context = context or self.context

    def login(self, user, password):
        pass

    def close(self):
        pass


@pytest.fixture(autouse=True)
def fakes(monkeypatch):
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(smtplib, "SMTP_SSL", FakeSMTP)
    monkeypatch.setattr(tenant_smtp, "socket", _dns(lambda h, p, *a, **k: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (HOSTS[h], p))] if h in HOSTS else (_ for _ in ()).throw(socket.gaierror("unknown"))))


@pytest.mark.parametrize("host", ["localhost", "127.0.0.1", "10.0.0.5", "169.254.169.254", "metadata.google.internal", "192.168.1.1", "[::1]", "0.0.0.0", "smtp", "http://smtp.alpha.test", "a b.test"])
def test_smtp_endpoint_guard_refuses_internal_and_malformed_servers(host, monkeypatch):
    internal = {"localhost": "127.0.0.1", "metadata.google.internal": "169.254.169.254", "smtp": "10.1.2.3"}
    monkeypatch.setattr(tenant_smtp, "socket", _dns(lambda h, p, *a, **k: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (internal.get(h, "10.9.9.9"), p))]))
    with pytest.raises(tenant_smtp.SmtpEndpointRefused):
        tenant_smtp.resolve_public_addresses(host, 587)


@pytest.mark.parametrize("address", ["127.0.0.1", "10.1.1.1", "172.16.0.9", "192.168.0.1", "169.254.169.254", "100.64.0.1", "::1", "fe80::1", "fd00::1", "::ffff:127.0.0.1", "2002:7f00:1::1", "224.0.0.1", "0.0.0.0"])
def test_a_public_looking_name_that_resolves_to_an_internal_address_is_refused(address, monkeypatch):
    fam = socket.AF_INET6 if ":" in address else socket.AF_INET
    monkeypatch.setattr(tenant_smtp, "socket", _dns(lambda h, p, *a, **k: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("8.8.8.8", p)), (fam, socket.SOCK_STREAM, 6, "", (address, p))]))
    with pytest.raises(tenant_smtp.SmtpEndpointRefused, match="private or internal"):  # one bad answer among good ones is enough
        tenant_smtp.resolve_public_addresses("smtp.rebind.test", 587)


@pytest.mark.parametrize("port", [22, 80, 443, 3306, 6379, 5432, 0, 99999])
def test_only_mail_ports_are_allowed(port):
    with pytest.raises(tenant_smtp.SmtpEndpointRefused, match="port"):
        tenant_smtp.resolve_public_addresses("smtp.alpha.test", port)


def test_the_connection_goes_to_the_checked_address_and_certificates_are_verified():
    conn = tenant_smtp.MailboxConnection(host="smtp.alpha.test", port=587, username="u", password="p", encryption="starttls")
    client = tenant_smtp._open(conn)
    assert client.address == "8.8.8.8"  # the address that was checked, not the name looked up again
    assert client._host == "smtp.alpha.test"  # certificate is checked against the name the company entered
    assert client.context.verify_mode == ssl.CERT_REQUIRED and client.context.check_hostname is True
    ssl_client = tenant_smtp._open(tenant_smtp.MailboxConnection(host="smtp.beta.test", port=465, username="u", password="p", encryption="ssl"))
    assert ssl_client.context.verify_mode == ssl.CERT_REQUIRED and ssl_client.address == "8.8.4.4"


def test_header_injection_through_names_is_neutralised():
    msg = svc.build_message(from_name="John\r\nBcc: spy@evil.test", from_email="dispatch@alpha.test", to="a@example.com", subject="Hi\r\nBcc: x@y.z", body="x")
    assert "Bcc" not in msg.keys() and "\n" not in msg["Subject"] and msg["From"].count("<") == 1


def test_actor_survives_a_queue_round_trip():
    actor = te.EmailActor.person(5, user_id="9", source="background_job")
    assert te.EmailActor.from_dict(json.loads(json.dumps(actor.as_dict()))) == actor
