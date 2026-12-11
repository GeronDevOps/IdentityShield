import re
import unicodedata
from dataclasses import dataclass
from ipaddress import IPv4Address, IPv6Address, ip_address
from urllib.parse import urlsplit

import idna
from tldextract import TLDExtract

MAX_URL_LENGTH = 2048
SUFFIXES = TLDExtract(cache_dir=None, suffix_list_urls=(), include_psl_private_domains=True)
AUTHORITY = re.compile(r"(?P<host>\[[0-9a-fA-F:.]+\]|[^:\[\]]+)(?::(?P<port>[0-9]{1,5}))?")
USERINFO = re.compile(r"(?:[A-Za-z0-9._~!$&'()*+,;=:-]|%[a-fA-F0-9]{2})+")
NUMERIC_LABEL = re.compile(r"(?:[0-9]+|0x[0-9a-f]*)")
AUTH_TERMS = frozenset({
    "account", "auth", "clave", "cuenta", "identidad", "login", "password", "signin",
    "verifica", "verificar", "verify",
})


class InvalidURL(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class URLFeatures:
    redacted_input: str
    host: str
    registered_domain: str | None
    registered_label: str | None
    host_length: int
    url_length: int
    subdomains: int
    ip_literal: bool
    internationalized_host: bool
    separators: int
    userinfo: bool
    auth_terms: bool
    plain_http: bool
    custom_port: bool


def domain_parts(host: str) -> tuple[str | None, str | None, int]:
    if host == "localhost":
        return None, None, 0
    extracted = SUFFIXES(host)
    if extracted.suffix:
        return (
            extracted.top_domain_under_public_suffix or None,
            extracted.domain or None,
            len(extracted.subdomain.split(".")) if extracted.subdomain else 0,
        )
    # Default PSL rule '*' also covers the reserved laboratory suffix .example.
    labels = host.split(".")
    return ".".join(labels[-2:]), labels[-2], len(labels) - 2


def parse_url(value: str) -> URLFeatures:
    if not 1 <= len(value) <= MAX_URL_LENGTH or any(
        char in '\\<>"`' or char.isspace() or unicodedata.category(char).startswith("C")
        for char in value
    ):
        raise InvalidURL("invalid URL")
    if re.search(r"%(?![0-9a-fA-F]{2})", value):
        raise InvalidURL("invalid URL")

    try:
        parts = urlsplit(value)
        if parts.scheme not in ("http", "https") or not parts.netloc:
            raise ValueError
        userinfo, marker, authority = parts.netloc.rpartition("@")
        match = AUTHORITY.fullmatch(authority)
        if not match or (marker and not USERINFO.fullmatch(userinfo)):
            raise ValueError
        original_host, port_text = match.groups()
        port = int(port_text) if port_text else None
        if port is not None and not 1 <= port <= 65535:
            raise ValueError

        address: IPv4Address | IPv6Address | None = None
        if original_host.startswith("["):
            address = IPv6Address(original_host[1:-1])
            host = f"[{address.compressed}]"
        else:
            host = idna.encode(original_host, uts46=True, std3_rules=True).decode("ascii")
            host = host.removesuffix(".")
            try:
                address = ip_address(host)
            except ValueError:
                labels = host.split(".")
                # Browsers also recognize shortened, octal and hex IPv4 forms.
                if NUMERIC_LABEL.fullmatch(labels[-1]) or (len(labels) == 1 and host != "localhost"):
                    raise ValueError from None
            if address and original_host != host:
                raise ValueError
    except ValueError:
        raise InvalidURL("invalid URL") from None

    standard_port = 443 if parts.scheme == "https" else 80
    custom_port = port is not None and port != standard_port
    domain, registered_label, subdomains = (None, None, 0) if address else domain_parts(host)
    # Look only at fixed lexical terms. Credentials, query and fragment never feed the rules.
    tokens = set(re.findall(r"[a-z]+", f"{host} {parts.path}".lower()))
    return URLFeatures(
        redacted_input=f"{parts.scheme}://{host}" + (f":{port}" if custom_port else ""),
        host=host,
        registered_domain=domain,
        registered_label=registered_label,
        host_length=len(host),
        url_length=len(value),
        subdomains=subdomains,
        ip_literal=address is not None,
        internationalized_host=(not original_host.isascii()
                                or any(label.startswith("xn--") for label in host.split("."))),
        separators=host.count("-") + host.count("."),
        userinfo=bool(marker),
        auth_terms=bool(tokens & AUTH_TERMS),
        plain_http=parts.scheme == "http",
        custom_port=custom_port,
    )
