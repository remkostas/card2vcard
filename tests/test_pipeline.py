import base64
import io
import json
import os
import sys

import httpx
import openai
import vobject
from PIL import Image

# Make the app package importable when running pytest from the repo root.
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))

from db import vault_enabled  # noqa: E402
from formatters import to_qr_image, to_vcard  # noqa: E402
from ocr_core import extract  # noqa: E402
from schemas import BusinessCardSchema  # noqa: E402


def _sample_card():
    return BusinessCardSchema(
        full_name="Jordan Avery",
        company="Northwind Labs",
        title="Head of Partnerships",
        emails=["jordan.avery@northwind.example", "j.avery@northwind.example"],
        phones=["+49 30 1234567"],
        website="https://northwind.example",
        address="Friedrichstrasse 12, 10117 Berlin",
    )


def test_vcard_has_required_envelope():
    out = to_vcard(_sample_card())
    assert out.startswith("BEGIN:VCARD")
    assert out.strip().endswith("END:VCARD")
    assert "VERSION:3.0" in out


def test_vcard_parses_with_real_parser():
    """The generated .vcf must round-trip through a real vCard parser."""
    out = to_vcard(_sample_card())
    card = vobject.readOne(out)
    assert card.fn.value == "Jordan Avery"
    assert card.org.value[0] == "Northwind Labs"
    emails = {e.value for e in card.contents.get("email", [])}
    assert "jordan.avery@northwind.example" in emails
    assert len(card.contents.get("email", [])) == 2  # both emails kept
    assert len(card.contents.get("tel", [])) == 1


def test_vcard_n_field_splits_name():
    out = to_vcard(_sample_card())
    card = vobject.readOne(out)
    # N is structured as Family;Given;...
    assert card.n.value.family == "Avery"
    assert card.n.value.given == "Jordan"


def test_vcard_skips_empty_fields():
    out = to_vcard(BusinessCardSchema(full_name="Solo Name"))
    assert "ORG:" not in out
    assert "TITLE:" not in out
    assert "EMAIL" not in out


def test_qr_image_is_generated():
    out = to_vcard(_sample_card())
    img = to_qr_image(out)
    assert img.size[0] > 0 and img.size[1] > 0


def test_mock_backend_runs_keyless():
    card = extract(b"not-a-real-image", BusinessCardSchema, backend="mock")
    assert isinstance(card, BusinessCardSchema)
    assert card.full_name
    # full mock pipeline must produce a parseable vCard
    parsed = vobject.readOne(to_vcard(card))
    assert parsed.fn.value == card.full_name


def test_special_characters_and_line_breaks_survive():
    out = to_vcard(BusinessCardSchema(
        full_name="Jan de Vries", company="Smith; Jones, Ltd", address="Main St 1\n20095 Hamburg",
        website="https://a.example\nTEL:123",
    ))
    card = vobject.readOne(out)
    assert card.org.value[0] == "Smith; Jones, Ltd"
    assert card.adr.value.street == "Main St 1\n20095 Hamburg"
    assert "tel" not in card.contents  # a line break cannot add extra fields


def test_card_without_a_person_uses_the_company():
    assert vobject.readOne(to_vcard(BusinessCardSchema(company="Northwind"))).fn.value == "Northwind"


def test_vault_needs_all_settings_and_a_password(monkeypatch):
    names = ["AIRTABLE_API_KEY", "AIRTABLE_BASE_ID", "AIRTABLE_TABLE_NAME", "GRADIO_PASSWORD"]
    for n in names:
        monkeypatch.delenv(n, raising=False)
    for n in names:
        assert not vault_enabled()
        monkeypatch.setenv(n, "x")
    assert vault_enabled()


def test_openai_request(monkeypatch):
    """Runs the real SDK against a fake HTTP server: no key, no cost."""
    seen = {}

    def reply(request):
        seen.update(json.loads(request.content))
        contact = {"full_name": "Jane Doe", "company": None, "title": None, "emails": ["j@doe.example"],
                   "phones": [], "website": None, "address": None}
        return httpx.Response(200, json={
            "id": "x", "object": "chat.completion", "created": 0, "model": "m",
            "choices": [{"index": 0, "finish_reason": "stop",
                         "message": {"role": "assistant", "content": json.dumps(contact)}}]})

    real = openai.OpenAI
    monkeypatch.setattr(openai, "OpenAI", lambda **kw: real(
        **kw, http_client=httpx.Client(transport=httpx.MockTransport(reply))))
    monkeypatch.setenv("OPENAI_API_KEY", "test")
    monkeypatch.setenv("OPENAI_MODEL", "some-model")

    png = io.BytesIO()
    Image.new("RGBA", (4000, 1000)).save(png, format="PNG")
    card = extract(png.getvalue(), BusinessCardSchema)

    assert card.full_name == "Jane Doe" and card.emails == ["j@doe.example"]
    assert seen["model"] == "some-model"
    schema = seen["response_format"]["json_schema"]
    assert schema["strict"] is True
    assert "default" not in json.dumps(schema)  # strict mode rejects defaults
    url = seen["messages"][1]["content"][0]["image_url"]["url"]
    sent = Image.open(io.BytesIO(base64.b64decode(url.split(",", 1)[1])))
    assert sent.format == "JPEG" and sent.size == (2048, 512)


def test_unknown_backend_raises():
    try:
        extract(b"x", BusinessCardSchema, backend="nope")
    except ValueError:
        return
    raise AssertionError("expected ValueError for unknown backend")
