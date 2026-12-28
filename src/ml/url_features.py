"""Deterministic lexical features from a locally parsed URL string."""

from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
import ipaddress
import json
from math import log2
import re
import unicodedata
from urllib.parse import urlsplit

from src.preprocessing.url_dataset import _OFFLINE_TLD_EXTRACTOR

MAX_URL_CHARS = 8192
KEYWORDS = ("signin", "login", "verification", "verify", "password", "account",
            "secure", "update", "wallet", "bonus", "reward", "otp")
_KEYWORD_RE = re.compile("|".join(KEYWORDS), re.IGNORECASE | re.ASCII)
_ENCODED = re.compile(r"%[0-9a-fA-F]{2}")
_BAD_PERCENT = re.compile(r"%(?![0-9a-fA-F]{2})")
_HTTP = re.compile(r"^(https?)://", re.IGNORECASE | re.ASCII)
_EXPLICIT_SCHEME = re.compile(r"^([a-z][a-z0-9+.-]*):", re.IGNORECASE | re.ASCII)
_SCHEMELESS_PORT = re.compile(r"^[^:/?#]+:[0-9]+(?:[/#?]|$)", re.ASCII)
_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", re.ASCII)

BASE_DEFINITIONS = {
    "body_length": "Code points in the URL after removing HTTP(S) or leading //.",
    "hostname_length": "Code points in the lowercased parsed hostname, excluding brackets and trailing dot.",
    "registered_domain_length": "Code points in the offline suffix-derived registered domain, or fallback hostname.",
    "subdomain_count": "Nonempty labels before a recognized registered domain; zero for fallback hosts.",
    "path_length": "Raw path code points, including slash separators.",
    "path_depth": "Nonempty path components separated by slash.",
    "body_digit_count": "Unicode digit characters in the scheme-free body.",
    "body_digit_ratio": "Body digit count divided by body length.",
    "hostname_digit_count": "Unicode digit characters in the parsed hostname.",
    "body_hyphen_count": "ASCII hyphens in the scheme-free body.",
    "body_special_count": "Code points in the body for which Python isalnum() is false.",
    "hostname_is_ip": "One for a literal IPv4 or IPv6 hostname, else zero.",
    "hostname_has_punycode": "One if any raw hostname label begins with xn--, else zero.",
    "hostname_has_unicode": "One if the hostname has any non-ASCII code point, else zero.",
    "percent_encoded_count": "Count of literal percent plus two hexadecimal digits in the body.",
    "query_parameter_count": "Count of nonempty ampersand-delimited components in the raw query.",
    "query_length": "Raw query code points, excluding the initial question mark.",
    "keyword_hit_count": "Non-overlapping, case-insensitive keyword substring hits in the scheme-free body.",
    "body_entropy": "Shannon entropy in bits per code point of the scheme-free body.",
    "has_explicit_port": "One for an explicitly supplied numeric port, else zero.",
    "has_userinfo": "One for user information before the host in the authority, else zero.",
    "fragment_length": "Raw fragment code points, excluding the initial hash sign.",
    "parse_failed": "One on a benchmark parse failure, with the remaining base values zero.",
}
SCHEME_DEFINITIONS = {
    "is_https": "One for an explicit HTTPS scheme, else zero.",
    "is_http": "One for an explicit HTTP scheme, else zero.",
}
BASE_FEATURES = tuple(BASE_DEFINITIONS)
SCHEME_FEATURES = BASE_FEATURES + tuple(SCHEME_DEFINITIONS)


class InvalidURL(ValueError):
    """Validation failure carrying a safe reason code without URL contents."""


@dataclass(frozen=True)
class PassiveURL:
    scheme: str
    body: str
    hostname: str
    registered_domain: str
    subdomain_count: int
    public_suffix: str
    ip_version: int | None
    path: str
    query: str
    fragment: str
    has_userinfo: bool
    port: int | None


@lru_cache(maxsize=16384)
def _domain(host: str) -> tuple[str, int, str, int | None]:
    try:
        address = ipaddress.ip_address(host)
        return host, 0, "", address.version
    except ValueError:
        pass
    try:
        ascii_host = host.encode("idna").decode("ascii").lower()
    except UnicodeError:
        raise InvalidURL("invalid_hostname") from None
    if len(ascii_host) > 253 or not all(_LABEL.fullmatch(label) for label in ascii_host.split(".")):
        raise InvalidURL("invalid_hostname")
    if re.fullmatch(r"[0-9.]+", ascii_host):
        raise InvalidURL("invalid_ip_address")
    ext = _OFFLINE_TLD_EXTRACTOR(host)
    registered = ext.top_domain_under_public_suffix
    return registered or host, len(ext.subdomain.split(".")) if registered and ext.subdomain else 0, ext.suffix, None


def lexical_scheme(value: str) -> str:
    """Read a literal explicit HTTP(S) prefix; the baseline uses nothing else."""
    match = _HTTP.match(value.strip())
    return match.group(1).lower() if match else ""


def parse_url(value: object) -> PassiveURL:
    """Parse without performing DNS, HTTP, or any external lookup."""
    if not isinstance(value, str):
        raise InvalidURL("expected_url_string")
    url = value.strip()
    if len(url) > MAX_URL_CHARS + len("https://"):
        raise InvalidURL("url_too_long")
    if not url:
        raise InvalidURL("empty_url")
    if "\\" in url or any(char.isspace() or unicodedata.category(char).startswith("C") for char in url):
        raise InvalidURL("invalid_url_character")
    match = _HTTP.match(url)
    if match:
        scheme, body = match.group(1).lower(), url[match.end():]
    elif url.startswith("//"):
        scheme, body = "", url[2:]
    else:
        if _EXPLICIT_SCHEME.match(url) and not _SCHEMELESS_PORT.match(url):
            raise InvalidURL("unsupported_or_malformed_scheme")
        scheme, body = "", url
    if len(body) > MAX_URL_CHARS:
        raise InvalidURL("url_too_long")
    if _BAD_PERCENT.search(body):
        raise InvalidURL("invalid_percent_encoding")
    try:
        parsed = urlsplit("//" + body)
        host = parsed.hostname
        port = parsed.port
    except ValueError:
        raise InvalidURL("malformed_authority_or_port") from None
    if not host:
        raise InvalidURL("missing_hostname")
    authority = parsed.netloc.rsplit("@", 1)[-1]
    if authority.endswith(":") or parsed.netloc.count("@") > 1:
        raise InvalidURL("malformed_authority_or_port")
    if authority.startswith("[") and not re.fullmatch(r"\[[^\]]+\](?::[0-9]+)?", authority):
        raise InvalidURL("malformed_authority_or_port")
    host = host.removesuffix(".").lower()
    registered, depth, suffix, ip_version = _domain(host)
    if authority.startswith("[") and ip_version != 6:
        raise InvalidURL("invalid_ip_address")
    return PassiveURL(scheme, body, host, registered, depth, suffix, ip_version, parsed.path,
                      parsed.query, parsed.fragment, "@" in parsed.netloc, port)


def feature_vector(parsed: PassiveURL, *, include_scheme: bool = False) -> tuple[float, ...]:
    """Produce the frozen ordered vector using only the scheme-free body and parts."""
    body, host = parsed.body, parsed.hostname
    digits = sum(char.isdigit() for char in body)
    entropy = -sum((count / len(body)) * log2(count / len(body)) for count in Counter(body).values())
    values = (
        len(body), len(host), len(parsed.registered_domain), parsed.subdomain_count,
        len(parsed.path), sum(bool(part) for part in parsed.path.split("/")),
        digits, digits / len(body), sum(char.isdigit() for char in host),
        body.count("-"), sum(not char.isalnum() for char in body), parsed.ip_version is not None,
        any(label.startswith("xn--") for label in host.split(".")), not host.isascii(),
        len(_ENCODED.findall(body)), sum(bool(part) for part in parsed.query.split("&")), len(parsed.query),
        len(_KEYWORD_RE.findall(body)), entropy, parsed.port is not None,
        parsed.has_userinfo, len(parsed.fragment), 0,
    )
    if include_scheme:
        values += (parsed.scheme == "https", parsed.scheme == "http")
    return values


def keyword_matches(parsed: PassiveURL) -> list[str]:
    return sorted({match.lower() for match in _KEYWORD_RE.findall(parsed.body)})


def feature_schema() -> dict:
    return {
        "version": "phiusiil-passive-lexical-v1",
        "maximum_scheme_free_code_points": MAX_URL_CHARS,
        "keywords": list(KEYWORDS),
        "definitions": {**BASE_DEFINITIONS, **SCHEME_DEFINITIONS},
        "rf_no_scheme": list(BASE_FEATURES),
        "rf_with_scheme": list(SCHEME_FEATURES),
        "benchmark_parse_failure": "Keep every row; zero base values except parse_failed, preserve explicit scheme flags.",
    }


def schema_sha256() -> str:
    return sha256(json.dumps(feature_schema(), sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
