"""Phone number search: parsing, carrier info, and messaging app presence."""

import phonenumbers
from phonenumbers import carrier as carrier_lookup, geocoder, timezone
from phonenumbers import PhoneNumberFormat as NumberFormat

from osent.http import fetch

def _number_type_label(number_type):
    labels = {
        phonenumbers.PhoneNumberType.MOBILE: "mobile",
        phonenumbers.PhoneNumberType.FIXED_LINE: "fixed_line",
        phonenumbers.PhoneNumberType.FIXED_LINE_OR_MOBILE: "fixed_or_mobile",
        phonenumbers.PhoneNumberType.TOLL_FREE: "toll_free",
        phonenumbers.PhoneNumberType.PREMIUM_RATE: "premium_rate",
        phonenumbers.PhoneNumberType.VOIP: "voip",
        phonenumbers.PhoneNumberType.PAGER: "pager",
        phonenumbers.PhoneNumberType.VOICEMAIL: "voicemail",
    }
    return labels.get(number_type, "unknown")


WHATSAPP_URL = "https://wa.me/{digits}"
TELEGRAM_URL = "https://t.me/+"


def scan(number, region=None):
    try:
        parsed = phonenumbers.parse(number, region)
    except phonenumbers.NumberParseException as exc:
        return {"error": "invalid_number", "message": str(exc)}

    if not phonenumbers.is_valid_number(parsed):
        return {"error": "invalid_number", "message": f"not a valid phone number: {number!r}"}

    e164 = phonenumbers.format_number(parsed, NumberFormat.E164)
    digits = str(parsed.country_code) + str(parsed.national_number)

    checks = [
        {
            "source": "WhatsApp",
            "status": "link",
            "url": WHATSAPP_URL.format(digits=digits),
            "note": "Open the link to check WhatsApp registration",
        },
        {
            "source": "Telegram",
            "status": "link",
            "url": "https://web.telegram.org",
            "note": "Add the number to your Telegram contacts to check registration",
        },
        {
            "source": "Truecaller",
            "status": "link",
            "url": f"https://www.truecaller.com/search/intl/{digits}",
            "note": "Manual review via Truecaller",
        },
    ]

    carrier_name = carrier_lookup.name_for_number(parsed, "en") or None

    return {
        "input": number,
        "e164": e164,
        "international": phonenumbers.format_number(parsed, NumberFormat.INTERNATIONAL),
        "national": phonenumbers.format_number(parsed, NumberFormat.NATIONAL),
        "country": geocoder.description_for_number(parsed, "en"),
        "region": geocoder.description_for_number(parsed, "ar"),
        "carrier": carrier_name,
        "timezones": list(timezone.time_zones_for_number(parsed)),
        "number_type": _number_type_label(phonenumbers.number_type(parsed)),
        "checks": checks,
    }
