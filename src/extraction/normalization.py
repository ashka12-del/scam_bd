"""Canonical keys for local extraction and exact historical search."""

from decimal import Decimal
import ipaddress
import re
from urllib.parse import urlsplit

from src.ml.url_features import InvalidURL, parse_url
from src.preprocessing.text_preprocessing import normalize_text

BENGALI_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
PHONE_CORE = r"(?:\(\+?880\)|00880|\+?880|0)[ .\t-]*1[ .\t-]?[3-9](?:[ .\t-]?[0-9]){8}"
PHONE_RE = re.compile(r"(?<![\w+])" + PHONE_CORE + r"(?![\w-])")
SYMBOLIC_PHONE = re.compile(r"TEST-(?:PHONE|SUPPORT|VICTIM)-[0-9]{3}|[+]880-0000-[0-9]{6}", re.I)
SYMBOLIC_PAYMENT = re.compile(r"PAYMENT_ID_[0-9]{3}", re.I)
TRANSACTION = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{5,31}")
EMAIL_RE = re.compile(
    r"(?<![\w.%+@-])([A-Za-z0-9_%+-]+(?:\.[A-Za-z0-9_%+-]+)*)@"
    r"((?:[^\W_]|-)+(?:\.(?:[^\W_]|-)+)+)(?![\w@-])", re.UNICODE,
)
HANDLE_RE = re.compile(r"(?<![\w.%+@-])@[A-Za-z0-9_](?:[A-Za-z0-9_.]{0,28}[A-Za-z0-9_])?(?![\w@])")
SUPPORTED_PLATFORMS = frozenset({"facebook", "instagram", "telegram", "x", "tiktok"})
PROVIDERS = {
    "bkash": "bkash", "b-kash": "bkash", "বিকাশ": "bkash", "বিক্যাশ": "bkash",
    "nagad": "nagad", "নগদ": "nagad", "rocket": "rocket", "রকেট": "rocket",
    "upay": "upay", "উপায়": "upay", "উপায়": "upay",
}
TRACKERS = frozenset({"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "fbclid", "gclid"})
_NUMBER = r"(?:[0-9]{1,3}(?:,[0-9]{2,3})+|[0-9]+)(?:\.[0-9]{1,2})?"
_CURRENCY = r"BDT|Tk\.?|টাকা|টাকায়|টাকায়|৳|USD|\$|EUR|€|GBP|£"
AMOUNT_RE = re.compile(
    rf"(?<![\w.,])(?:(?P<before>{_CURRENCY})[ \t]*(?P<bn>{_NUMBER})"
    rf"|(?P<an>{_NUMBER})[ \t]*(?P<after>{_CURRENCY}))(?![\w,])", re.I,
)
_CURRENCY_CODES = {
    "bdt": "BDT", "tk": "BDT", "টাকা": "BDT", "টাকায়": "BDT", "টাকায়": "BDT", "৳": "BDT",
    "usd": "USD", "$": "$", "eur": "EUR", "€": "EUR", "gbp": "GBP", "£": "GBP",
}


def normalize_phone(raw: str, *, synthetic_mode: bool = False) -> str | None:
    value = normalize_text(raw).translate(BENGALI_DIGITS)
    if synthetic_mode and SYMBOLIC_PHONE.fullmatch(value):
        return value.upper()
    if not re.fullmatch(PHONE_CORE, value):
        return None
    digits = "".join(c for c in value if c.isascii() and c.isdigit())
    if digits.startswith("00880"):
        digits = digits[2:]
    if digits.startswith("0"):
        digits = "880" + digits[1:]
    return "+" + digits if re.fullmatch(r"8801[3-9][0-9]{8}", digits) else None


def normalize_payment(raw: str, *, synthetic_mode: bool = False) -> str | None:
    value = normalize_text(raw)
    if synthetic_mode and SYMBOLIC_PAYMENT.fullmatch(value):
        return value.upper()
    return normalize_phone(value)


def ascii_host(host: str) -> str:
    try:
        return ipaddress.ip_address(host).compressed
    except ValueError:
        return host.encode("idna").decode("ascii").lower().removesuffix(".")


def normalize_email(raw: str) -> str | None:
    match = EMAIL_RE.fullmatch(raw.strip())
    if not match or len(match[1]) > 64 or len(raw.strip()) > 254:
        return None
    try:
        parsed = parse_url(match[2])
        return match[1] + "@" + ascii_host(parsed.hostname)
    except (InvalidURL, UnicodeError):
        return None


def normalize_url(raw: str) -> dict | None:
    """Lowercase/IDNA the hostname only. Keep the exact query and fragment tail."""
    try:
        parsed = parse_url(raw)
        parts = urlsplit("//" + parsed.body)
        host = ascii_host(parsed.hostname)
        registered = ascii_host(parsed.registered_domain) if parsed.public_suffix else None
    except (InvalidURL, UnicodeError, ValueError):
        return None
    prefix = f"{parsed.scheme}://" if parsed.scheme else ("//" if raw.strip().startswith("//") else "")
    authority = parts.netloc.rsplit("@", 1)
    userinfo = authority[0] + "@" if len(authority) == 2 else ""
    tail = parsed.body[len(parts.netloc):]
    original_host_port = authority[-1]
    # Preserve an explicit port's original spelling and keep brackets around IPv6.
    if parsed.ip_version == 6:
        port = original_host_port.split("]", 1)[1]
        host_port = f"[{host}]{port}"
    else:
        _, separator, port = original_host_port.partition(":")
        host_port = host + separator + port
    head = prefix + userinfo + host_port
    normalized = head + tail
    before_fragment, mark, fragment = tail.partition("#")
    path, query_mark, query = before_fragment.partition("?")
    components = query.split("&")
    kept = [component for component in components if component.partition("=")[0].lower() not in TRACKERS]
    comparison = (
        head + path + ("?" + "&".join(kept) if kept else "") + mark + fragment
        if query_mark and len(kept) != len(components) else normalized
    )
    return {
        "normalized_value": normalized, "comparison_key": comparison, "hostname": host,
        "registered_domain": registered, "authority_start": len(parsed.scheme) + 3 if parsed.scheme else len(prefix),
        "authority": parts.netloc,
        "has_userinfo": parsed.has_userinfo,
    }


def normalize_amount(raw: str) -> tuple[str, str] | None:
    match = AMOUNT_RE.fullmatch(normalize_text(raw).translate(BENGALI_DIGITS))
    if not match:
        return None
    digits = match["bn"] or match["an"]
    integer = digits.partition(".")[0]
    if "," in integer and len(integer.rsplit(",", 1)[1]) != 3:
        return None
    if len(integer.replace(",", "")) > 15:
        return None
    currency = _CURRENCY_CODES[(match["before"] or match["after"]).lower().rstrip(".")]
    rendered = format(Decimal(digits.replace(",", "")).normalize(), "f")
    return f"{rendered} {currency}", currency


def normalize_handle(raw: str) -> str | None:
    value = raw.strip()
    value = value if value.startswith("@") else "@" + value
    return value.lower() if HANDLE_RE.fullmatch(value) else None
