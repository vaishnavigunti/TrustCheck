"""Exercise message input, findings, and reports through the public API routes."""

import base64
from email.message import EmailMessage
from uuid import uuid4

import pytest

from app.core.rate_limit import api_limiter, auth_limiter, generation_limiter
from app.schemas.verification import MAX_EMAIL_TEXT


@pytest.fixture(autouse=True)
def separate_rate_limit_windows(monkeypatch):
    for limiter in (api_limiter, auth_limiter, generation_limiter):
        monkeypatch.setattr(limiter, "requests", {})
        monkeypatch.setattr(limiter, "blocked", {})


@pytest.fixture
def email_headers(client):
    account = client.post("/api/v1/auth/register", json={
        "email": f"email_check_{uuid4().hex[:12]}@example.com",
        "full_name": "Email Test",
        "password": "TestPassword!38",
    })
    assert account.status_code == 201, account.text
    return {"Authorization": f"Bearer {account.json()['tokens']['access_token']}"}


def _check_email(client, headers, email_message):
    response = client.post(
        "/api/v1/verifications/",
        headers=headers,
        json={"verification_type": "email", "email_message": email_message},
    )
    assert response.status_code == 201, response.text
    details = client.get(f"/api/v1/verifications/{response.json()['id']}", headers=headers)
    assert details.status_code == 200, details.text
    assert details.json()["status"] == "completed"
    return details.json()


@pytest.mark.parametrize(
    ("message", "outcome"),
    [
        ("We never ask you to pay an equipment fee. Please review the job description.", "insufficient_evidence"),
        ("Please pay the processing fee immediately and send your password.", "suspicious"),
    ],
)
def test_pasted_email_does_not_claim_authentication(client, email_headers, message, outcome):
    note = "PRIVATE-EXAMPLE-DETAIL"
    result = _check_email(client, email_headers, {
        "sender": "recruiter@example.com",
        "reply_to": "replies@example.net" if outcome == "suspicious" else None,
        "subject": note,
        "body": message,
        "expected_domain": "example.com",
    })
    findings = {finding["check_name"]: finding for finding in result["findings"]}
    assert result["verification_type"] == "email"
    assert findings["email_assessment"]["evidence"]["outcome"] == outcome
    assert findings["message_authentication"]["title"] == "Authentication unavailable"
    assert note not in str(result)
    if outcome == "suspicious":
        assert findings["payment_request"]["severity"] == "critical"
        assert findings["sensitive_data_request"]["severity"] == "critical"
        assert findings["urgency"]["severity"] == "warning"
        assert findings["reply_to_mismatch"]["severity"] == "warning"
        report = client.post(
            "/api/v1/reports/", headers=email_headers, json={"verification_id": result["id"]},
        )
        assert report.status_code == 201, report.text


@pytest.mark.parametrize(
    ("link_domain", "outcome"),
    [
        ("example.com", "no_clear_red_flags"),
        ("example.net", "suspicious"),
    ],
)
def test_original_email_reports_headers_and_actual_link_domains(client, email_headers, link_domain, outcome):
    message = EmailMessage()
    message["From"] = "recruiter@example.com"
    message["Subject"] = "Interview scheduling"
    message["Authentication-Results"] = "mx.example.com; spf=pass; dkim=pass; dmarc=pass"
    message.set_content(f'<a href="https://{link_domain}/schedule?token=PRIVATE-123">https://example.com/schedule</a>', subtype="html")
    result = _check_email(client, email_headers, {
        "original_base64": base64.b64encode(message.as_bytes()).decode("ascii"),
    })
    findings = {finding["check_name"]: finding for finding in result["findings"]}
    assert findings["email_assessment"]["evidence"]["outcome"] == outcome
    assert findings["message_authentication"]["evidence"]["reported"]["dmarc"] == ["pass"]
    assert link_domain in findings["link_destinations"]["evidence"]["link_domains"]
    assert ("link_display_mismatch" in findings) == (link_domain != "example.com")
    assert "PRIVATE-123" not in str(result)


def test_invalid_email_input_does_not_echo_the_message(client, email_headers):
    invalid = client.post(
        "/api/v1/verifications/",
        headers=email_headers,
        json={
            "verification_type": "email",
            "email_message": {"sender": "recruiter@example.com", "body": "PRIVATE-MESSAGE" + "x" * MAX_EMAIL_TEXT},
        },
    )
    assert invalid.status_code == 422, invalid.text
    assert "PRIVATE-MESSAGE" not in invalid.text

    bad_file = client.post(
        "/api/v1/verifications/",
        headers=email_headers,
        json={"verification_type": "email", "email_message": {"original_base64": "invalid base64"}},
    )
    assert bad_file.status_code == 422, bad_file.text
