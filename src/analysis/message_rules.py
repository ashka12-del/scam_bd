"""Shared local phrase cues and original-text span matching."""

import re


def _word(pattern: str) -> re.Pattern:
    # Python's \b may split off a Bengali combining mark.
    return re.compile(r"(?<![\w\u0980-\u09ff])(?:" + pattern + r")(?![\w\u0980-\u09ff])", re.IGNORECASE)


PATTERNS = {
    "mfs": _word(r"bkash|b[\s-]?kash|nagad|mfs|wallet|বিকাশ|বিক্যাশ|নগদ|মোবাইল\s+ব্যাংকিং|mobile\s+banking"),
    "account": _word(r"account|wallet|kyc|অ্যাকাউন্ট|একাউন্ট|অ্যাকাউন্টের|কেওয়াইসি|hisab"),
    "shop": _word(r"shop(?:ping)?|store|order|parcel|checkout|invoice|smartphone|shoes|seller|দোকান|অর্ডার|পার্সেল|কেনাকাটা|dokaan|parcel"),
    "job": _word(r"jobs?|hiring|recruitment|recruiting|data\s+entry|career|চাকরি|চাকরির|নিয়োগ|নিয়োগ|chakri|niyog"),
    "reward": _word(r"prize|lottery|reward|bonus|cashback|giveaway|পুরস্কার|লটারি|বোনাস|ক্যাশব্যাক|puroshkar|purashkar"),
    "winner": _word(r"won|winner|winning|jitechen|jitesen|জিতেছেন|জিতেছ|জিতলেন|জয়ী|নির্বাচিত"),
    "claim": _word(r"claim|redeem|collect\s+your|visit|দাবি\s+করুন|দাবি\s+করতে|পেতে|ভিজিট\s+করুন|pete|claim\s+korun"),
    "social": _word(r"facebook|instagram|whatsapp|telegram|social\s+media|helpdesk\s+page|ফেসবুক|ফেইসবুক|ইনস্টাগ্রাম|হোয়াটসঅ্যাপ|fb\s+page"),
    "identity": _word(r"official\s+(?:support|helpdesk|mfs|agent|page|representative)|security\s+alert\s+from|fake\s+(?:[\w-]+\s+){0,2}(?:page|agent|helpdesk|account)|verified\s+(?:page|agent)|অফিসিয়াল\s+(?:এজেন্ট|সাপোর্ট|পেজ)|অফিসিয়াল\s+(?:এজেন্ট|সাপোর্ট|পেজ)|আমি\s+(?:ব্যাংক|বিকাশ)\s+থেকে|official\s+agent|ami\s+bank\s+theke"),
    "fee": _word(r"advance(?:[\s-]+payment)?|deposit|registration\s+fee|processing\s+fee|clearance\s+fee|service\s+fee|parcel\s+fee|fee|অগ্রিম|ফি|জামানত|ag(r|g)im|advance\s+dite"),
    "pay": _word(r"pay|send|deposit|transfer|demanded|asked\s+(?:for|me\s+to\s+send)|required|requesting|পাঠান|পাঠাতে|জমা\s+দিন|ফি\s+দিন|টাকা\s+দিন|দিতে\s+হবে|pathan|pathate|dite"),
    "amount": re.compile(r"(?:৳\s*\d[\d,.]*|\d[\d,.]*\s*(?:BDT|Tk|টাকা|taka))", re.IGNORECASE),
    "beneficiary": re.compile(r"\bPAYMENT_ID_[0-9]+\b", re.IGNORECASE),
    "refund": _word(r"refund|mistaken\s+transfer|ফেরত\s+দিন|ভুল\s+করে|ferot\s+din"),
    "otp": _word(r"otp|one[\s-]+time\s+(?:password|code)|verification\s+code|ওটিপি|ওটিপিটি|ভেরিফিকেশন\s+কোড"),
    "pin": _word(r"pin|পিন|পিনটি"),
    "credential": _word(r"password|passcode|login\s+(?:details|credentials)|security\s+code|পাসওয়ার্ড|পাসওয়ার্ড|লগইন\s+তথ্য|password\s+ta"),
    "request": _word(r"share|send|give|enter|submit|provide|tell|confirm|verify|disclose|update|দিন|বলুন|পাঠান|জানান|দিয়ে\s+দিন|দিয়ে\s+দিন|যাচাই\s+করুন|আপডেট\s+করুন|din|bolun|pathan|update\s+korun|verify\s+korun"),
    "threat": _word(r"(?:account|wallet)\s+(?:will\s+be\s+)?(?:suspend(?:ed)?|blocked|closed|locked)|suspend\s+hoye\s+jabe|account\s+bondho|বন্ধ\s+হয়ে\s+যাবে|বন্ধ\s+হয়ে\s+যাবে|অ্যাকাউন্ট\s+বন্ধ|legal\s+action|you\s+will\s+be\s+arrested|আইনি\s+ব্যবস্থা"),
    "urgent": _word(r"urgent|immediately|right\s+now|act\s+now|today|flash\s+deal|last\s+chance|জরুরি|এখনই|আজই|একদম\s+এখন|ekhoni|ajkei|ajke[iy]?"),
    "deadline": _word(r"within\s+\d+\s+(?:minutes?|hours?|days?)|\d+\s*(?:ঘণ্টা|ঘন্টা|মিনিট)(?:র)?\s+মধ্যে|final\s+deadline|last\s+chance|shesh\s+shomoy"),
    "link": re.compile(r"https?://[^\s<>\"]+", re.IGNORECASE),
}

# A local safeguard, applied only to action and sensitive-data cues.
_NEG_BEFORE = re.compile(
    r"(?:\b(?:never|do\s*not|don['’]t|does\s+not|won['’]t|will\s+not|no\s+(?:need|fees?|payment|registration|advance)|no)\b"
    r"|কখনও|কখনো|দরকার\s+নেই|প্রয়োজন\s+নেই|\bkokhono\b|\bkono\s+proyojon\s+nei\b)[^.!?।;\n]{0,48}$",
    re.IGNORECASE,
)
_NEG_AFTER = re.compile(
    r"^\s*(?:(?:করবেন|দেবেন|দিবেন|বলবেন|দিন|দেন|করুন|পাঠাবেন|পাঠান|দিতে|bolben|dib(en|a)|diben|pathaben)\s+না"
    r"|না(?![\w\u0980-\u09ff])|দরকার\s+নেই|প্রয়োজন\s+নেই|(?:is\s+)?(?:not\s+required|waived)"
    r"|(?:is\s+)?never\s+required|(?:(?:korben|diben|pathaben)\s+)?(?:na|nei)\b)",
    re.IGNORECASE,
)
_SENSITIVE = {"pay", "fee", "request", "otp", "pin", "credential"}


def find_cues(text: str) -> dict[str, list[dict]]:
    """Return literal, half-open offsets into the original Python string."""
    found = {}
    for cue, pattern in PATTERNS.items():
        spans = []
        for match in pattern.finditer(text):
            start, end = match.span()
            if cue in _SENSITIVE and (
                _NEG_BEFORE.search(text[max(0, start - 65):start])
                or _NEG_AFTER.match(text[end:end + 45])
            ):
                continue
            spans.append({"cue": cue, "start": start, "end": end, "text": match.group()})
        if spans:
            found[cue] = spans
    return found


def contextual_evidence(
    cues: dict, required: tuple[str, ...], *, window: int = 180, clause_text: str | None = None,
) -> list[dict]:
    """Find one nearby combination with at least one span per required cue."""
    groups = [cues.get(cue, []) for cue in required]
    if not all(groups):
        return []
    for anchor in min(groups, key=len):
        spans = [min(group, key=lambda span: abs(span["start"] - anchor["start"])) for group in groups]
        unique = {(span["start"], span["end"]) for span in spans}
        start, end = min(span["start"] for span in spans), max(span["end"] for span in spans)
        if len(unique) != len(spans) or end - start > window:
            continue
        if clause_text is not None and re.search(r"[.!?।;\n]", clause_text[start:end]):
            continue
        return sorted(spans, key=lambda span: (span["start"], span["end"], span["cue"]))
    return []
