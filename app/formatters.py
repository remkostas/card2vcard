import io

import qrcode
import qrcode.constants
from PIL import Image

from schemas import BusinessCardSchema


def _escape(value: str) -> str:
    """Escape a text value for vCard 3.0 (RFC 2426)."""
    value = value.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
    return "\\n".join(value.splitlines())


def _one_line(value: str) -> str:
    return " ".join(value.split())


def to_vcard(card: BusinessCardSchema) -> str:
    lines = ["BEGIN:VCARD", "VERSION:3.0"]

    # FN and N are mandatory, so a card without a person falls back to the company.
    if not card.full_name:
        fallback = _escape(card.company or "Unknown")
        lines += [f"FN:{fallback}", "N:;;;;"]
    else:
        lines.append(f"FN:{_escape(card.full_name)}")
        parts = card.full_name.rsplit(" ", 1)
        if len(parts) == 2:
            lines.append(f"N:{_escape(parts[1])};{_escape(parts[0])};;;")
        else:
            lines.append(f"N:{_escape(card.full_name)};;;;")

    if card.company:
        lines.append(f"ORG:{_escape(card.company)}")

    if card.title:
        lines.append(f"TITLE:{_escape(card.title)}")

    for email in card.emails:
        if email.strip():
            lines.append(f"EMAIL;TYPE=INTERNET:{_one_line(email)}")

    for phone in card.phones:
        if phone.strip():
            lines.append(f"TEL;TYPE=WORK,VOICE:{_one_line(phone)}")

    if card.website:
        lines.append(f"URL:{_one_line(card.website)}")

    if card.address:
        lines.append(f"ADR;TYPE=WORK:;;{_escape(card.address)};;;;")

    lines.append("END:VCARD")
    return "\r\n".join(lines) + "\r\n"


def to_qr_image(vcard_str: str) -> Image.Image:
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=4,
    )
    qr.add_data(vcard_str)
    qr.make(fit=True)

    img_obj = qr.make_image(fill_color="black", back_color="white")
    buf = io.BytesIO()
    img_obj.save(buf, format="PNG")
    buf.seek(0)
    return Image.open(buf).copy()
