import json
import socket

import pytest
import requests

from src.extraction import extract_indicators
from src.extraction.normalization import normalize_amount, normalize_phone


def occurrences(result):
    return [item for group in result["indicators"] for item in group["occurrences"]]


@pytest.mark.parametrize("raw", [
    "01712-345678", "+৮৮০ ১৭১২ ৩৪৫৬৭৮", "008801712345678", "(+880) 1712 345678",
])
def test_mobile_normalizes_local_international_and_bengali(raw):
    assert normalize_phone(raw) == "+8801712345678"


@pytest.mark.parametrize("raw", ["01212345678", "017123456789", "001234567890", "+880000000000", "01712x345678"])
def test_phone_rejects_non_mobile_shapes(raw):
    assert normalize_phone(raw) is None
    assert not occurrences(extract_indicators(raw))


def test_bounded_roles_and_same_canonical_occurring_twice():
    text = "Caller 01712-345678 rang. My contact is +880 1712 345678."
    result = extract_indicators(text)
    assert result["canonical_count"] == 1
    rows = occurrences(result)
    assert [row["contextual_role"] for row in rows] == ["reported_caller", "victim_or_reporter_contact"]
    for row in rows:
        assert text[row["start"]:row["end"]] == row["raw_value"]
        evidence = row["supporting_evidence"]
        assert text[evidence["start"]:evidence["end"]] == evidence["text"]


def test_payment_support_and_provider_are_contextual():
    rows = occurrences(extract_indicators(
        "Send ৫০০ টাকা to bKash ০১৭১২৩৪৫৬৭৮. Customer support at 01812345678. My number is 01912345678.",
    ))
    by_raw = {row["raw_value"]: row for row in rows}
    receiver = by_raw["০১৭১২৩৪৫৬৭৮"]
    assert (receiver["indicator_type"], receiver["contextual_role"], receiver["provider"]) == (
        "payment_id", "requested_payment_receiver", "bkash",
    )
    assert by_raw["01812345678"]["contextual_role"] == "customer_support_contact"
    assert by_raw["01912345678"]["contextual_role"] == "victim_or_reporter_contact"
    bare = occurrences(extract_indicators("bKash. 01712345678."))[0]
    assert bare["indicator_type"] == "phone" and bare["contextual_role"] == "unknown"


@pytest.mark.parametrize("message", [
    "Send your OTP to 01712345678.",
    "Send your verification code immediately to this number: 01712345678.",
    "Call 01712345678 to share your OTP.",
    "আপনার ওটিপি 01712345678 নম্বরে পাঠান।",
    "আপনার 01712345678 নম্বরে ওটিপি পাঠান।",
    "Apnar OTP 01712345678 number-e pathan.",
])
def test_credential_destination_stays_a_phone_with_an_unclear_role(message):
    rows = occurrences(extract_indicators(message))
    assert [(row["indicator_type"], row["contextual_role"]) for row in rows] == [("phone", "unknown")]
    assert message[rows[0]["start"]:rows[0]["end"]] == "01712345678"


def test_payment_and_credential_destinations_in_the_same_message_stay_separate():
    rows = occurrences(extract_indicators(
        "Send your OTP to 01712345678 and send 500 BDT to 01812345678."
    ))
    by_raw = {row["raw_value"]: (row["indicator_type"], row["contextual_role"]) for row in rows}
    assert by_raw["01712345678"] == ("phone", "unknown")
    assert by_raw["01812345678"] == ("payment_id", "requested_payment_receiver")


@pytest.mark.parametrize(("message", "kind", "role"), [
    ("Send your OTP to our number 01712345678", "phone", "unknown"),
    ("Send your OTP to bKash number 01712345678", "phone", "unknown"),
    ("Send the OTP code to agent 01712345678", "phone", "unknown"),
    ("Send your password to 01712345678", "phone", "unknown"),
    ("apnar OTP ta 01712345678 e pathan", "phone", "unknown"),
    ("Send 500 tk to 01712345678 share your OTP after payment", "payment_id", "requested_payment_receiver"),
])
def test_explicit_transfer_and_extended_credential_wording(message, kind, role):
    destination = next(row for row in occurrences(extract_indicators(message))
                       if row["raw_value"] == "01712345678")
    assert (destination["indicator_type"], destination["contextual_role"]) == (kind, role)


def test_payment_id_named_as_a_credential_destination_has_no_payment_role():
    rows = occurrences(extract_indicators("Send your OTP to PAYMENT_ID_001.", synthetic_mode=True))
    assert [(row["indicator_type"], row["contextual_role"]) for row in rows] == [("payment_id", "unknown")]
    assert not occurrences(extract_indicators("Never share your OTP with anyone."))


def test_transaction_sender_social_and_amount_across_sources():
    original = "Email from Notice@EXAMPLE.org. TrxID: AbC98765. Requested registration fee ১,২৫০.৫০ টাকা."
    description = "Facebook page @ExampleUser. Instagram profile @ExampleUser."
    rows = occurrences(extract_indicators(original, incident_description=description))
    assert {row["normalized_value"] for row in rows if row["indicator_type"] == "transaction_id"} == {"AbC98765"}
    email = next(row for row in rows if row["indicator_type"] == "email")
    assert email["normalized_value"] == "Notice@example.org"
    assert email["contextual_role"] == "reported_sender_email"
    handles = [row for row in rows if row["indicator_type"] == "social_handle"]
    assert {(row["normalized_value"], row["platform"]) for row in handles} == {
        ("@exampleuser", "facebook"), ("@exampleuser", "instagram"),
    }
    amount = next(row for row in rows if row["indicator_type"] == "amount")
    assert amount["normalized_value"] == "1250.5 BDT"
    assert amount["contextual_role"] == "requested_registration_fee"
    assert normalize_amount("$10") == ("10 $", "$")
    for row in rows:
        text = original if row["source_field"] == "original_message" else description
        assert text[row["start"]:row["end"]] == row["raw_value"]
    assert json.loads(json.dumps(rows, ensure_ascii=False)) == rows


def test_urls_preserve_identity_meaningful_query_idna_and_raw_spans(monkeypatch):
    def forbidden(*_, **__):
        pytest.fail("Unexpected network use")

    monkeypatch.setattr(socket, "getaddrinfo", forbidden)
    monkeypatch.setattr(socket.socket, "connect", forbidden)
    monkeypatch.setattr(requests.sessions.Session, "request", forbidden)
    first = "https://Bücher.Example.com.bd/Pay?order=10&utm_source=chat#check"
    second = "https://xn--bcher-kva.example.com.bd/Pay?order=11&utm_source=chat#check"
    result = extract_indicators(f"Confirm at {first}.", submitted_url=second)
    urls = [group for group in result["indicators"] if group["indicator_type"] == "url"]
    assert len(urls) == 2
    assert urls[0]["normalized_value"] == first.replace("Bücher.Example", "xn--bcher-kva.example")
    assert urls[0]["occurrences"][0]["comparison_key"].endswith("/Pay?order=10#check")
    assert urls[1]["occurrences"][0]["comparison_key"].endswith("/Pay?order=11#check")
    host = next(group for group in result["indicators"] if group["indicator_type"] == "hostname")
    assert host["normalized_value"] == "xn--bcher-kva.example.com.bd" and len(host["occurrences"]) == 2
    domain = next(group for group in result["indicators"] if group["indicator_type"] == "registered_domain")
    assert domain["normalized_value"] == "example.com.bd"
    assert domain["occurrences"][0]["raw_value"] == "Example.com.bd"


def test_synthetic_tokens_are_explicitly_opt_in():
    text = "Pay 500 BDT to PAYMENT_ID_001. Customer support at TEST-SUPPORT-001. ref REF-ORDER-123."
    production = extract_indicators(text)
    assert {group["indicator_type"] for group in production["indicators"]} == {"amount"}
    fictional = extract_indicators(text, synthetic_mode=True)
    lookup = {row["raw_value"]: row for row in occurrences(fictional)}
    assert lookup["PAYMENT_ID_001"]["contextual_role"] == "requested_payment_receiver"
    assert lookup["TEST-SUPPORT-001"]["contextual_role"] == "customer_support_contact"
    assert lookup["REF-ORDER-123"]["indicator_type"] == "reference_id"
