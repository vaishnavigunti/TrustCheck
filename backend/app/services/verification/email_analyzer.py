"""Analyze job emails without fetching links or retaining the message."""

import base64
import binascii
import re
from difflib import SequenceMatcher
from email import policy
from email.errors import MessageError
from email.message import EmailMessage
from email.parser import BytesParser
from ipaddress import ip_address
from urllib.parse import urlsplit

from bs4 import BeautifulSoup
from email_validator import EmailNotValidError, validate_email

from app.core.exceptions import ValidationError
from app.models.verification_finding import FindingCategory, FindingSeverity
from app.schemas.verification import MAX_EMAIL_BYTES, MAX_EMAIL_TEXT, EmailVerificationInput
from app.services.verification.evidence_builder import EvidenceFinding


URL = re.compile(r"""https?://[^\s<>"']+""", re.IGNORECASE)
DOMAIN = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9-]{2,63}", re.IGNORECASE)
AUTH_RESULT = re.compile(
    r"(?:^|;)\s*(spf|dkim|dmarc)\s*=\s*(pass|fail|softfail|neutral|none|temperror|permerror|policy)\b",
    re.IGNORECASE,
)
NEGATED_REQUEST = re.compile(
    r"\b(?:never|do not|don't|will not|won't|not required|no need|no upfront fee)\b",
    re.IGNORECASE,
)
PAYMENT_REQUEST = re.compile(
    r"\b(?:pay|send|transfer|submit|deposit)\b.{0,85}"
    r"(?:\b(?:fee|upfront|deposit|equipment|training|processing|registration|USD|INR|EUR)\b|[$₹€])"
    r"|\b(?:fee|payment|deposit)\b.{0,60}\b(?:required|mandatory|due|upfront)\b",
    re.IGNORECASE,
)
SENSITIVE_REQUEST = re.compile(
    r"\b(?:send|share|enter|provide|submit|upload|reply with|verify)\b.{0,85}"
    r"\b(?:password|passcode|otp|verification code|one.time code|bank (?:account|details)|"
    r"card (?:number|details)|social security|government id|passport|aadhaar|pan card)\b",
    re.IGNORECASE,
)
URGENCY = re.compile(
    r"\b(?:act now|immediately|urgent|within \d+ (?:hours?|minutes?)|"
    r"offer (?:will )?expir(?:es|e|ing)|last chance|limited time)\b",
    re.IGNORECASE,
)


def _hostname(url: str) -> str | None:
    try:
        host = urlsplit(url.rstrip(".,);!?")).hostname
        if not host or "%" in host:
            return None
        normalized = host.rstrip(".").encode("idna").decode("ascii").lower()
        if len(normalized) <= 253 and DOMAIN.fullmatch(normalized):
            return normalized
        return str(ip_address(normalized))
    except (ValueError, UnicodeError):
        return None


def _address_domain(address: str) -> str:
    try:
        return validate_email(address, check_deliverability=False).ascii_domain.lower()
    except EmailNotValidError:
        raise ValidationError("Enter a valid sender or reply-to email address.") from None


def _message_domain(message: EmailMessage, header: str) -> str | None:
    try:
        addresses = message[header].addresses if message[header] is not None else ()
    except (AttributeError, ValueError, IndexError):
        raise ValidationError("The original email contains an invalid address header.") from None
    if len(addresses) > 1 or len(message.get_all(header, [])) > 1:
        raise ValidationError("The original email must have a single sender and reply-to address.")
    return _address_domain(addresses[0].addr_spec) if addresses else None


def _original_message(value: str) -> EmailMessage:
    try:
        raw = base64.b64decode(value, validate=True)
        if not raw or len(raw) > MAX_EMAIL_BYTES:
            raise ValidationError("Upload an original email file up to 1 MB.")
        return BytesParser(policy=policy.default).parsebytes(raw)
    except (binascii.Error, ValueError, MessageError, RecursionError):
        raise ValidationError("The file could not be read as an original email.") from None


def _body_content(message: EmailMessage) -> tuple[str, bool]:
    try:
        part = message.get_body(preferencelist=("html", "plain"))
        if part is None:
            return "", False
        payload = part.get_payload(decode=True) or b""
        try:
            text = payload.decode(part.get_content_charset() or "utf-8", errors="replace")
        except LookupError:
            text = payload.decode("utf-8", errors="replace")
        return text, part.get_content_type() == "text/html"
    except (ValueError, MessageError, RecursionError):
        raise ValidationError("The body of the original email could not be read.") from None


def _same_domain(host: str, domain: str) -> bool:
    return host == domain or host.endswith("." + domain)


def _finding(
    check: str,
    severity: FindingSeverity,
    title: str,
    description: str,
    evidence: dict | None = None,
) -> EvidenceFinding:
    return EvidenceFinding(FindingCategory.EMAIL, check, severity, title, description, evidence)


def analyze_email(data: EmailVerificationInput) -> list[EvidenceFinding]:
    """Return findings containing only the metrics and domains used in the assessment."""
    authentication: dict[str, set[str]] = {}
    is_html = False
    if data.original_base64:
        if any((data.sender, data.reply_to, data.subject, data.body)):
            raise ValidationError("Choose an original email file or enter the message details.")
        message = _original_message(data.original_base64)
        sender = _message_domain(message, "From")
        if sender is None:
            raise ValidationError("The original email is missing a readable From address.")
        reply_to = _message_domain(message, "Reply-To")
        subject = str(message.get("Subject", ""))[:998]
        body, is_html = _body_content(message)
        for header in message.get_all("Authentication-Results", []):
            for method, result in AUTH_RESULT.findall(str(header).lower()):
                authentication.setdefault(method, set()).add(result)
    else:
        if not data.sender or not data.body:
            raise ValidationError("Enter the sender address and paste the message body, or upload an original email.")
        sender = _address_domain(data.sender)
        reply_to = _address_domain(data.reply_to) if data.reply_to else None
        subject, body = data.subject or "", data.body

    expected = None
    if data.expected_domain:
        expected = _hostname("https://" + data.expected_domain)
        if not expected or not DOMAIN.fullmatch(expected) or any(char in data.expected_domain for char in "/:@?#"):
            raise ValidationError("Enter the official company domain, such as example.com.")
        expected = expected.removeprefix("www.")

    limited_body = len(body) > MAX_EMAIL_TEXT
    body = body[:MAX_EMAIL_TEXT]
    destinations: set[str] = set()
    mismatches: set[str] = set()
    if is_html:
        soup = BeautifulSoup(body, "html.parser")
        for element in soup(["script", "style", "template"]):
            if not element.decomposed:
                element.decompose()
        for link in soup.find_all("a", href=True):
            href = link["href"].strip()
            if href.startswith("//"):
                href = "https:" + href
            if not href.lower().startswith(("https://", "http://")):
                continue
            destination = _hostname(href)
            if destination is None:
                continue
            destinations.add(destination)
            displayed = URL.fullmatch(link.get_text(strip=True))
            visible_host = _hostname(displayed[0]) if displayed else None
            if visible_host and visible_host != destination:
                mismatches.add(destination)
        body = soup.get_text(" ", strip=True)

    for url in URL.findall(subject + "\n" + body):
        host = _hostname(url)
        if host:
            destinations.add(host)

    flags: list[EvidenceFinding] = []
    if reply_to and reply_to != sender:
        flags.append(_finding(
            "reply_to_mismatch", FindingSeverity.WARNING, "Reply-to domain differs from the sender",
            "Replies go to a different domain. Confirm that the company uses this address.",
            {"sender_domain": sender, "reply_to_domain": reply_to},
        ))
    if expected and not _same_domain(sender, expected):
        resembles_expected = SequenceMatcher(None, sender, expected).ratio() >= 0.8
        flags.append(_finding(
            "sender_domain_mismatch", FindingSeverity.WARNING,
            "Sender uses a similar but different company domain" if resembles_expected else "Sender outside the expected company domain",
            "The From address uses a different domain from the company domain you supplied.",
            {"sender_domain": sender, "expected_domain": expected},
        ))
    if mismatches:
        flags.append(_finding(
            "link_display_mismatch", FindingSeverity.WARNING, "Link text and destination differ",
            "A link shows one domain but points to a different one.",
            {"destination_domains": sorted(mismatches)[:10]},
        ))
    if authentication.get("dmarc") == {"fail"}:
        flags.append(_finding(
            "reported_dmarc_failure", FindingSeverity.WARNING, "DMARC failure reported in the email",
            "Confirm the reported result in your mail provider. Forwarding and mail setup can affect authentication.",
        ))

    requests = [part for part in re.split(r"[.!?\r\n]+", f"{subject}\n{body}") if not NEGATED_REQUEST.search(part)]
    for pattern, check, title, description in (
        (PAYMENT_REQUEST, "payment_request", "Possible upfront payment request",
         "The message appears to request a payment, fee, or deposit. Confirm the job independently before paying."),
        (SENSITIVE_REQUEST, "sensitive_data_request", "Possible request for sensitive information",
         "The message appears to request credentials, financial information, or identity documents."),
    ):
        if any(pattern.search(part) for part in requests):
            flags.append(_finding(check, FindingSeverity.CRITICAL, title, description))
    if URGENCY.search(subject + "\n" + body):
        flags.append(_finding(
            "urgency", FindingSeverity.WARNING, "Urgent language found",
            "The message pressures you to act quickly. Check the request before replying.",
        ))

    flags.sort(key=lambda finding: finding.severity != FindingSeverity.CRITICAL)
    if flags:
        outcome = "suspicious"
        label = "Suspicious"
        guidance = "Review the flagged evidence and confirm the request through the company's official careers page or a known contact."
    elif authentication.get("dmarc") != {"pass"} or not body.strip() or limited_body:
        outcome = "insufficient_evidence"
        label = "Insufficient evidence"
        guidance = "The available message did not trigger a risk signal. Check the original message in your mail provider for more evidence."
    else:
        outcome = "no_clear_red_flags"
        label = "No clear red flags found"
        guidance = "The available checks found no clear warning signs. Confirm the opportunity before sharing information or paying anything."

    reported = {method: sorted(values) for method, values in authentication.items()}
    auth_description = ", ".join(f"{method.upper()}: {' / '.join(values)}" for method, values in reported.items())
    sample_domains = sorted(destinations)[:10]
    link_description = f"Found {len(destinations)} linked domains. "
    if sample_domains:
        link_description += f"Examples: {', '.join(sample_domains)}. "
    if limited_body:
        link_description += "The scan covered the first 60,000 characters of the message body. "
    return [
        _finding("email_assessment", FindingSeverity.INFO, label, guidance, {"outcome": outcome}),
        *flags,
        _finding(
            "sender_domains", FindingSeverity.INFO, "Sender domains reviewed",
            f"From domain: {sender}." + (f" Reply-to domain: {reply_to}." if reply_to else ""),
            {"sender_domain": sender, "reply_to_domain": reply_to, "expected_domain": expected},
        ),
        _finding(
            "message_authentication", FindingSeverity.INFO,
            "Authentication reported in the file" if reported else "Authentication unavailable",
            f"{auth_description}. TrustCheck displays these reported values without independently verifying them."
            if reported else "No SPF, DKIM, or DMARC results were available in this submission.",
            {"reported": reported},
        ),
        _finding(
            "link_destinations", FindingSeverity.INFO, "Link domains reviewed",
            link_description + "TrustCheck does not open the links.",
            {"link_domain_count": len(destinations), "link_domains": sample_domains, "body_truncated": limited_body},
        ),
    ]
