"""Conservative role rules based on nearby text, not indicator identity."""

import re

from src.extraction.normalization import AMOUNT_RE, BENGALI_DIGITS, PROVIDERS, SUPPORTED_PLATFORMS
from src.preprocessing.text_preprocessing import normalize_text

_BOUNDARY = re.compile(r"[!?।;\r\n]|\.(?=\s)")
_PAY = re.compile(
    r"\b(?:pay|send|transfer|deposit|fee|demanded|required|asked for|pathan|pathate|dite|"
    r"refund|advance|paben)\b|পাঠান|পাঠাতে|ফেরত\s+দিন|জমা\s+দিন|ফি\s+দিন|টাকা\s+দিন|ফি",
)
_NO_PAYMENT = re.compile(
    r"\b(?:no (?:registration |processing )?fee|(?:do not|don['’]t|never)\s+(?:pay|send|transfer|deposit))\b"
    r"|টাকা\s+পাঠাবেন\s+না|ফি\s+(?:লাগবে|প্রয়োজন)\s+না",
)
_RECEIVER_AFTER = re.compile(r"^(?:(?:e|te|এ|তে)\s+)?(?:ফেরত\s+দিন|পাঠান|জমা\s+দিন|pathan|pathate|dite)\b")
_CREDENTIAL = (
    r"(?:otp(?:\s+code)?|pin|password|passcode|one[-\s]+time\s+(?:code|password)|verification\s+code"
    r"|ওটিপি(?:টি)?|পিন(?:টি)?|ভেরিফিকেশন\s+কোড)(?:[-\s]+ta|টা)?"
)
_DESTINATION_WORD = (
    r"to|at|with|via|on|this|the|our|official|mobile|phone|number(?:-e)?|account|wallet"
    r"|agent(?:['’]s)?|b[\s-]?kash|nagad|rocket|এই|ei|e|te|নিচের|নম্বরে?|নাম্বারে?|nombor"
)
_LOCAL_SEND = r"পাঠান|পাঠাতে|pathan|pathate|দিন|din"
_CREDENTIAL_DESTINATION_BEFORE = re.compile(
    r"(?<![\w\u0980-\u09ff])" + _CREDENTIAL + r"(?![\w\u0980-\u09ff])"
    r"(?:\s+(?:now|immediately|ekhoni|এখনই|দ্রুত))?"
    r"(?:\s+(?:" + _LOCAL_SEND + r"))?"
    r"(?:\s+(?:" + _DESTINATION_WORD + r")){0,8}"
    r"(?:\s+(?:" + _LOCAL_SEND + r"))?\s*[:(]?\s*$",
)
_MONEY_DESTINATION_BEFORE = re.compile(
    r"(?:\b(?:send|pay|transfer|deposit|pathan|pathate)\b|পাঠান|জমা\s+দিন)\s+"
    r"(?:" + AMOUNT_RE.pattern + r"|\d[\d,.]*\s+taka)\s+(?:to|into|at|via|এই|ei)"
    r"(?:\s+(?:" + _DESTINATION_WORD + r")){0,7}\s*[:(]?\s*$",
    re.IGNORECASE,
)
_CREDENTIAL_DESTINATION_AFTER = re.compile(
    r"^\s*(?:(?:to\s+)?(?:send|share|provide)\s+(?:(?:your|our|the)\s+)?" + _CREDENTIAL
    + r"(?![\w\u0980-\u09ff])"
    r"|(?:e|te|এ|তে|নম্বরে|number-e)?\s*(?:আপনার\s+|apnar\s+)?" + _CREDENTIAL
    + r"\s+(?:" + _LOCAL_SEND + r")(?![\w\u0980-\u09ff]))",
)
_COMPLETED = re.compile(
    r"\b(?:already sent|i sent|i paid|already paid|transferred|was sent|pathiyechi|diyechi)\b"
    r"|পাঠিয়েছি|পাঠিয়েছি|পাঠিয়ে দিয়েছি|পাঠিয়ে দিয়েছি|দিয়ে দিয়েছি|দিয়ে দিয়েছি|ইতিমধ্যে",
)
_CLAIM = re.compile(r"\b(?:mistaken|mistakenly|by mistake|claimed transfer)\b|ভুল করে")
_VICTIM = re.compile(
    r"\b(?:my (?:contact|number|phone|email)|reporter(?:'s)? (?:contact|phone|email)|"
    r"victim(?:'s)? (?:contact|number|email)|follow-up note from|reply to)\b|আমার\s+(?:নম্বর|ফোন|ইমেইল)",
)
_SUPPORT = re.compile(
    r"\b(?:(?:customer |official )?support|support desk|helpdesk|hotline|cv to|help(?:@|\b))"
    r"|গ্রাহক\s+সেবা|কাস্টমার\s+কেয়ার|সাপোর্ট|হেল্পলাইন",
)
_CALLER = re.compile(r"\b(?:caller|called from|call|ring|phone from|kol korun)\b|কল\s+(?:করুন|দিন|এসেছে)|ফোন\s+করুন")
_INCIDENTAL = re.compile(r"\b(?:unrelated|separate|for reference only|incidental)\b|সম্পর্কহীন|অন্য\s+প্রসঙ্গে")
_LINK = re.compile(
    r"\b(?:click|visit|verify|link|apply at|register at|claim|update korun|confirm at|"
    r"via|form fill|pete|at)\b|ভিজিট\s+করুন|লিংক|লিঙ্ক|দাবি\s+করতে|যাচাই\s+করুন|দিন",
)
_SOCIAL = {
    "facebook": ("facebook", "fb", "ফেসবুক"), "instagram": ("instagram", "ইনস্টাগ্রাম"),
    "telegram": ("telegram", "টেলিগ্রাম"), "x": ("twitter", "x"),
    "tiktok": ("tiktok", "টিকটক"),
}
_AMOUNT_RULES = (
    (r"\b(?:register|registration|enrollment|নিবন্ধন)\b|রেজিস্ট্রেশন", "requested_registration_fee", "AM_REGISTRATION"),
    (r"\b(?:deposit|security deposit|জামানত)\b|ডিপোজিট", "requested_deposit", "AM_DEPOSIT"),
    (r"\b(?:advance|processing fee|clearance fee|parcel fee|ag(r|g)im)\b|অগ্রিম", "requested_advance_fee", "AM_ADVANCE"),
    (r"\b(?:won|winner|lottery|prize|bonus|cashback|jitechen)\b|জিতেছেন|পুরস্কার|বোনাস|ক্যাশব্যাক", "promised_prize_amount", "AM_REWARD"),
    (r"\b(?:asked for|demanded|selling|requested|requesting|pay|send)\b|চেয়েছে|চেয়েছে", "requested_amount", "AM_REQUEST"),
)


def evidence_window(text: str, start: int, end: int) -> tuple[int, int]:
    """Keep evidence bounded within the local clause and the original buffer."""
    left = max(0, start - 72)
    right = min(len(text), end + 48)
    separators = list(_BOUNDARY.finditer(text, left, start))
    boundary = _BOUNDARY.search(text, end, right)
    return separators[-1].end() if separators else left, boundary.start() if boundary else right


def _near_before(pattern: re.Pattern, before: str, *, max_gap: int = 25) -> bool:
    return any(len(before) - match.end() <= max_gap for match in pattern.finditer(before))


def explicit_provider(context: str) -> str | None:
    recognized = {
        provider for name, provider in PROVIDERS.items()
        if re.search(r"(?<![\w\u0980-\u09ff])" + re.escape(name) + r"(?![\w\u0980-\u09ff])", context)
    }
    return next(iter(recognized)) if len(recognized) == 1 else None


def platform_for_handle(context: str, source_platform: str | None) -> str | None:
    found = {
        platform for platform, names in _SOCIAL.items() for name in names if name != "x"
        if re.search(r"(?<![\w\u0980-\u09ff])" + re.escape(name) + r"(?![\w\u0980-\u09ff])", context)
    }
    # "X" alone is too ambiguous as a local cue; honor a declared platform.
    source = normalize_text(source_platform).casefold()
    if source == "twitter":
        source = "x"
    if len(found) == 1:
        return next(iter(found))
    return source if not found and source in SUPPORTED_PLATFORMS else None


def identify_role(kind: str, text: str, start: int, end: int) -> tuple[str, str, int, int]:
    left, right = evidence_window(text, start, end)
    before = normalize_text(text[left:start]).casefold()
    after = normalize_text(text[end:right]).casefold()
    context = f"{before} {after}"
    request = bool(_PAY.search(context) and not _NO_PAYMENT.search(context))
    role, rule = "unknown", "NO_CLEAR_CONTEXT"

    if kind in {"phone", "email", "payment_id"}:
        if _near_before(_VICTIM, before):
            role, rule = "victim_or_reporter_contact", "CONTACT_REPORTER"
        elif _near_before(_SUPPORT, before) or (kind == "email" and re.match(r"help|support", text[start:end], re.I)):
            role, rule = "customer_support_contact", "CONTACT_SUPPORT"
        elif kind != "email" and (
            _CREDENTIAL_DESTINATION_BEFORE.search(before) or _CREDENTIAL_DESTINATION_AFTER.match(after)
        ):
            # A transfer already directed at this number survives a following credential request.
            if (
                _MONEY_DESTINATION_BEFORE.search(before.translate(BENGALI_DIGITS))
                and not _NO_PAYMENT.search(before)
                and not _COMPLETED.search(before)
                and not _INCIDENTAL.search(context)
            ):
                role, rule = "requested_payment_receiver", "PAYMENT_DIRECTION"
            else:
                role, rule = "unknown", "CREDENTIAL_DESTINATION"
        elif kind == "phone" and _near_before(_CALLER, before, max_gap=12):
            role, rule = "reported_caller", "CONTACT_CALLER"
        elif _INCIDENTAL.search(context):
            role, rule = "unrelated_referenced_identifier", "CONTACT_INCIDENTAL"
        elif kind != "email" and request and (
            _RECEIVER_AFTER.search(after) or (
                not _COMPLETED.search(context)
                and (kind == "payment_id" or _near_before(_PAY, before, max_gap=30))
            )
        ):
            role, rule = "requested_payment_receiver", "PAYMENT_DIRECTION"
        elif kind == "email" and re.search(r"\b(?:from|sender|sent by)\s*[:<]?\s*$|থেকে\s*$", before):
            role, rule = "reported_sender_email", "EMAIL_SENDER"
    elif kind == "url":
        if _INCIDENTAL.search(context):
            role, rule = "unrelated_referenced_identifier", "URL_INCIDENTAL"
        elif _LINK.search(context) or request:
            role, rule = "suspicious_link", "URL_IN_REPORTED_ACTION"
    elif kind == "social_handle":
        if _SUPPORT.search(context):
            role, rule = "impersonated_support_handle", "HANDLE_SUPPORT_CLAIM"
        elif request or re.search(r"\b(?:fake seller|clone|impersonat\w+|seller|shop)\b|বিক্রেতা|নকল", context):
            role, rule = "impersonated_seller_handle", "HANDLE_REPORTED_SELLER"
    elif kind == "amount":
        if _CLAIM.search(context):
            role, rule = "claimed_transfer_amount", "AM_PAST_CLAIM"
        elif _COMPLETED.search(context):
            role, rule = "transferred_amount", "AM_REPORTED_COMPLETED"
        elif not _NO_PAYMENT.search(context):
            for pattern, candidate, code in _AMOUNT_RULES:
                if re.search(pattern, context):
                    role, rule = candidate, code
                    break
            if role == "unknown":
                role, rule = "mentioned_amount", "AM_MENTION"
    elif kind == "reference_id":
        role, rule = "unrelated_referenced_identifier", "REFERENCE_ONLY"
    return role, rule, left, right
