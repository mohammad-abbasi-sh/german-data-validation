#!/usr/bin/env python3
"""german-data-validation — deterministic validation of German identifiers.

Zero dependencies, Python 3.8+ standard library only. No network access:
every check is arithmetic on the value itself (check digits, structure,
format). A value that passes is *well-formed* — that never proves it was
issued, is registered, or belongs to the person presenting it. For
registration status use the official channels (VIES / BZSt for USt-IdNr,
the bank for an IBAN).

Covered identifiers (rule codes GDV-01..GDV-08):

  GDV-01 steuer-id        Steuerliche Identifikationsnummer (IdNr), 11 digits,
                          §139b AO repetition rule + ISO/IEC 7064 MOD 11,10
  GDV-02 ust-id           Umsatzsteuer-Identifikationsnummer, DE + 9 digits,
                          MOD 11,10 check digit over the first 8
  GDV-03 iban             German IBAN (DE, 22 chars, mod-97, BLZ + Konto);
                          other IBANs get the mod-97 check only
  GDV-04 bic              BIC / SWIFT code, 8 or 11 characters (ISO 9362)
  GDV-05 plz              Postleitzahl, 5 digits, leading zero is legal
  GDV-06 phone            German phone numbers, trunk 0 / +49 / 0049,
                          mobile vs landline, E.164 normalisation
  GDV-07 personalausweis  Personalausweisnummer, 10 chars, ICAO 9303 7-3-1
  GDV-08 steuernummer     Steuernummer of a Finanzamt — FORMAT recognition
                          only (13-digit ELSTER scheme, printed state
                          formats); the check digit is state-specific and
                          is deliberately not guessed here

CLI:
  german_data_validation.py check TYPE VALUE [VALUE ...] [--json]
  german_data_validation.py detect VALUE [--json]
  german_data_validation.py format TYPE VALUE
  german_data_validation.py audit FILE.csv [--map col=type,col=type] [--json]
  german_data_validation.py explain [TYPE]

Exit codes: 0 = valid / clean, 1 = invalid values found, 2 = usage error.
"""

import argparse
import csv
import json
import re
import sys
from collections import Counter

TYPES = (
    "steuer-id",
    "ust-id",
    "iban",
    "bic",
    "plz",
    "phone",
    "personalausweis",
    "steuernummer",
)

RULE_CODES = {
    "steuer-id": "GDV-01",
    "ust-id": "GDV-02",
    "iban": "GDV-03",
    "bic": "GDV-04",
    "plz": "GDV-05",
    "phone": "GDV-06",
    "personalausweis": "GDV-07",
    "steuernummer": "GDV-08",
}


def _result(type_, raw, normalized, errors, warnings=None, details=None):
    return {
        "type": type_,
        "rule": RULE_CODES[type_],
        "input": raw,
        "normalized": normalized,
        "valid": not errors,
        "errors": errors,
        "warnings": warnings or [],
        "details": details or {},
    }


def _digits_only(value):
    return re.sub(r"[\s\-/]", "", value.strip())


# --------------------------------------------------------------------------
# Shared check-digit arithmetic
# --------------------------------------------------------------------------

def mod_11_10_check_digit(payload_digits):
    """ISO/IEC 7064 MOD 11,10 check digit over a string of digits.

    Used by both the Steuer-IdNr (payload = first 10 digits) and the
    USt-IdNr (payload = first 8 digits).
    """
    product = 10
    for ch in payload_digits:
        total = (int(ch) + product) % 10
        if total == 0:
            total = 10
        product = (2 * total) % 11
    check = 11 - product
    if check == 10:
        check = 0
    return check


# --------------------------------------------------------------------------
# GDV-01  Steuerliche Identifikationsnummer (IdNr / Steuer-ID)
# --------------------------------------------------------------------------

def validate_steuer_id(raw):
    errors, warnings, details = [], [], {}
    if "/" in raw:
        errors.append("value contains slashes — that is the printed "
                      "Steuernummer shape (GDV-08), not the 11-digit "
                      "Steuer-IdNr")
        return _result("steuer-id", raw, _digits_only(raw), errors)
    value = _digits_only(raw)
    if not value.isdigit():
        errors.append("Steuer-IdNr consists of digits only — a value with "
                      "letters or slashes is probably a Steuernummer (GDV-08), "
                      "not the IdNr")
        return _result("steuer-id", raw, value, errors)
    if len(value) != 11:
        errors.append("Steuer-IdNr has exactly 11 digits, got %d" % len(value))
        return _result("steuer-id", raw, value, errors)
    if value[0] == "0":
        errors.append("first digit is 0 — issued IdNr never start with 0 "
                      "(leading-zero numbers are test numbers only)")
    first_ten = value[:10]
    counts = Counter(first_ten)
    repeated = {d: c for d, c in counts.items() if c > 1}
    if len(repeated) != 1:
        errors.append(
            "§139b AO repetition rule violated: among the first 10 digits "
            "exactly one digit must repeat (twice, or since 2016 three "
            "times); found repeats %s" % (dict(sorted(repeated.items())) or "none"))
    else:
        digit, count = next(iter(repeated.items()))
        details["repeated_digit"] = digit
        details["repeat_count"] = count
        if count > 3:
            errors.append("digit %s appears %d times in the first 10 digits; "
                          "at most three occurrences are possible" % (digit, count))
        elif count == 3 and digit * 3 in first_ten:
            errors.append("digit %s appears three times consecutively; the "
                          "three occurrences may not stand directly next to "
                          "each other" % digit)
    expected = mod_11_10_check_digit(first_ten)
    details["expected_check_digit"] = expected
    if expected != int(value[10]):
        errors.append("check digit mismatch: MOD 11,10 over the first 10 "
                      "digits gives %d, the number ends in %s"
                      % (expected, value[10]))
    details["formatted"] = "%s %s %s %s" % (value[0:2], value[2:5],
                                            value[5:8], value[8:11])
    return _result("steuer-id", raw, value, errors, warnings, details)


# --------------------------------------------------------------------------
# GDV-02  Umsatzsteuer-Identifikationsnummer (USt-IdNr / VAT ID)
# --------------------------------------------------------------------------

def validate_ust_id(raw):
    value = re.sub(r"[\s\-.]", "", raw.strip()).upper()
    errors, warnings, details = [], [], {}
    if value.startswith("DE"):
        digits = value[2:]
    elif value.isdigit():
        digits = value
        warnings.append("missing DE country prefix — a USt-IdNr is written "
                        "DE + 9 digits; without the prefix it is easily "
                        "confused with a Steuernummer")
    else:
        errors.append("USt-IdNr must start with DE followed by 9 digits")
        return _result("ust-id", raw, value, errors)
    if not digits.isdigit() or len(digits) != 9:
        errors.append("USt-IdNr has exactly 9 digits after DE, got %r" % digits)
        return _result("ust-id", raw, "DE" + digits, errors, warnings)
    if digits[0] == "0":
        errors.append("first digit after DE is 0 — issued USt-IdNr never "
                      "start with 0")
    expected = mod_11_10_check_digit(digits[:8])
    details["expected_check_digit"] = expected
    if expected != int(digits[8]):
        errors.append("check digit mismatch: MOD 11,10 over the first 8 "
                      "digits gives %d, the number ends in %s — this is the "
                      "classic placeholder/typo shape (DE123456789 fails "
                      "exactly here)" % (expected, digits[8]))
    details["formatted"] = "DE %s %s %s" % (digits[0:3], digits[3:6], digits[6:9])
    details["note"] = ("structure only — registration status is confirmed "
                       "via VIES or the BZSt eVatR service, not arithmetic")
    return _result("ust-id", raw, "DE" + digits, errors, warnings, details)


# --------------------------------------------------------------------------
# GDV-03  IBAN
# --------------------------------------------------------------------------

def _iban_mod97(iban):
    rearranged = iban[4:] + iban[:4]
    numeric = "".join(str(int(ch, 36)) if ch.isalpha() else ch
                      for ch in rearranged)
    remainder = 0
    for i in range(0, len(numeric), 7):
        remainder = int(str(remainder) + numeric[i:i + 7]) % 97
    return remainder


def validate_iban(raw):
    value = re.sub(r"\s", "", raw.strip()).upper()
    errors, warnings, details = [], [], {}
    if not re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]+", value):
        errors.append("IBAN shape is CC + 2 check digits + BBAN "
                      "(letters/digits, no separators in compact form)")
        return _result("iban", raw, value, errors)
    country = value[:2]
    details["country"] = country
    if country == "DE":
        if len(value) != 22:
            errors.append("German IBAN has exactly 22 characters, got %d"
                          % len(value))
        elif not value[4:].isdigit():
            errors.append("German BBAN is 18 digits (8-digit BLZ + 10-digit "
                          "account number); letters do not occur")
        else:
            details["blz"] = value[4:12]
            details["konto"] = value[12:22]
            details["konto_trimmed"] = value[12:22].lstrip("0") or "0"
    else:
        warnings.append("non-DE IBAN: only the mod-97 check is applied; "
                        "country length/structure tables are out of scope")
        if not 15 <= len(value) <= 34:
            errors.append("IBAN length %d is outside the ISO 13616 range "
                          "15-34" % len(value))
    if not errors and _iban_mod97(value) != 1:
        errors.append("mod-97 check failed — at least one digit is wrong "
                      "(transposed digits are the usual cause)")
    details["formatted"] = " ".join(value[i:i + 4]
                                    for i in range(0, len(value), 4))
    return _result("iban", raw, value, errors, warnings, details)


# --------------------------------------------------------------------------
# GDV-04  BIC
# --------------------------------------------------------------------------

def validate_bic(raw):
    value = re.sub(r"\s", "", raw.strip()).upper()
    errors, warnings, details = [], [], {}
    if len(value) not in (8, 11):
        errors.append("BIC has 8 characters (head office) or 11 (with "
                      "branch), got %d" % len(value))
        return _result("bic", raw, value, errors)
    if not re.fullmatch(r"[A-Z]{4}[A-Z]{2}[A-Z0-9]{2}([A-Z0-9]{3})?", value):
        errors.append("BIC shape is BBBB CC LL [BBB]: 4-letter bank code, "
                      "2-letter country, 2-char location, optional 3-char "
                      "branch (ISO 9362)")
        return _result("bic", raw, value, errors)
    details["bank_code"] = value[0:4]
    details["country"] = value[4:6]
    details["location"] = value[6:8]
    details["branch"] = value[8:11] if len(value) == 11 else None
    if value[4:6] != "DE":
        warnings.append("country segment is %s, not DE — valid BIC shape, "
                        "but not a German bank" % value[4:6])
    if len(value) == 11 and value[8:11] == "XXX":
        details["branch_note"] = "XXX = head office / primary office"
    return _result("bic", raw, value, errors, warnings, details)


# --------------------------------------------------------------------------
# GDV-05  Postleitzahl
# --------------------------------------------------------------------------

PLZ_REGIONS = {
    "0": "Sachsen / Sachsen-Anhalt / Thüringen / südliches Brandenburg",
    "1": "Berlin / Brandenburg / Mecklenburg-Vorpommern",
    "2": "Hamburg / Schleswig-Holstein / Niedersachsen / Bremen",
    "3": "Niedersachsen / Hessen / Nordrhein-Westfalen",
    "4": "Nordrhein-Westfalen / Niedersachsen",
    "5": "Nordrhein-Westfalen / Rheinland-Pfalz / Hessen",
    "6": "Hessen / Rheinland-Pfalz / Baden-Württemberg / Saarland",
    "7": "Baden-Württemberg",
    "8": "Bayern",
    "9": "Bayern / Thüringen",
}


def validate_plz(raw):
    value = raw.strip()
    errors, warnings, details = [], [], {}
    if re.fullmatch(r"D-\d{5}", value, re.IGNORECASE):
        warnings.append("D- prefix is obsolete (pre-1993 style); write the "
                        "bare 5-digit PLZ")
        value = value[2:]
    if not re.fullmatch(r"\d{5}", value):
        errors.append("PLZ is exactly 5 digits (leading zero included, "
                      "e.g. 01067 Dresden) — got %r" % value)
        return _result("plz", raw, value, errors, warnings)
    if value == "00000":
        errors.append("00000 is not an assigned PLZ")
    details["leitregion"] = PLZ_REGIONS[value[0]]
    details["note"] = ("format + region only; whether this exact PLZ is "
                       "assigned needs the Deutsche Post directory")
    return _result("plz", raw, value, errors, warnings, details)


# --------------------------------------------------------------------------
# GDV-06  Phone
# --------------------------------------------------------------------------

MOBILE_PREFIXES = ("151", "152", "155", "157", "159", "160", "162", "163",
                   "170", "171", "172", "173", "174", "175", "176", "177",
                   "178", "179")

# A few unambiguous big-city area codes (without trunk 0) for formatting.
KNOWN_AREA_CODES = {
    "30": "Berlin", "40": "Hamburg", "69": "Frankfurt am Main",
    "89": "München", "221": "Köln", "211": "Düsseldorf",
    "711": "Stuttgart", "341": "Leipzig", "351": "Dresden",
    "511": "Hannover", "421": "Bremen", "231": "Dortmund",
    "201": "Essen", "228": "Bonn", "721": "Karlsruhe",
    "621": "Mannheim", "911": "Nürnberg", "431": "Kiel",
}


def validate_phone(raw):
    original = raw.strip()
    errors, warnings, details = [], [], {}
    if re.search(r"\(\s*0\s*\)", original):
        errors.append("'(0)' trunk in parentheses combined with a country "
                      "code is not dialable — write +49 30 … or 030 …, "
                      "never +49 (0)30 …")
    value = re.sub(r"[\s\-/().]", "", original)
    if value.startswith("+49"):
        nsn = value[3:]
    elif value.startswith("0049"):
        nsn = value[4:]
    elif value.startswith("+"):
        errors.append("not a German number: country code is not +49")
        return _result("phone", raw, value, errors, warnings)
    elif value.startswith("0"):
        nsn = value[1:]
    else:
        errors.append("no trunk 0 and no +49/0049 country code — a German "
                      "number written bare like this cannot be dialled "
                      "as-is")
        return _result("phone", raw, value, errors, warnings)
    if not nsn.isdigit():
        errors.append("subscriber part contains non-digit characters")
        return _result("phone", raw, value, errors, warnings)
    if nsn.startswith("0"):
        errors.append("double trunk: after +49/0049 the 0 is dropped "
                      "(+49 30 …, not +49 030 …)")
        nsn = nsn.lstrip("0")
    if len(nsn) < 5:
        errors.append("national significant number is only %d digits — too "
                      "short for a German subscriber number" % len(nsn))
    if len(nsn) > 13:
        errors.append("national significant number is %d digits; +49 plus "
                      "this exceeds the E.164 maximum of 15 digits"
                      % len(nsn))
    mobile = next((p for p in MOBILE_PREFIXES if nsn.startswith(p)), None)
    if mobile:
        details["kind"] = "mobile"
        details["prefix"] = "0" + mobile
        rest = nsn[len(mobile):]
        if len(rest) < 6:
            errors.append("mobile subscriber part is only %d digits; "
                          "German mobile numbers carry 7-8 digits after "
                          "the 015x/016x/017x prefix" % len(rest))
        details["formatted_international"] = "+49 %s %s" % (mobile, rest)
        details["formatted_national"] = "0%s %s" % (mobile, rest)
    elif nsn[:1] in "23456789":
        details["kind"] = "landline"
        area = next((a for a in sorted(KNOWN_AREA_CODES, key=len,
                                       reverse=True)
                     if nsn.startswith(a)), None)
        if area:
            details["area_code"] = "0" + area
            details["area"] = KNOWN_AREA_CODES[area]
            rest = nsn[len(area):]
            details["formatted_international"] = "+49 %s %s" % (area, rest)
            details["formatted_national"] = "0%s %s" % (area, rest)
        else:
            details["formatted_international"] = "+49 " + nsn
            details["formatted_national"] = "0" + nsn
    else:
        errors.append("national part starts with %r — German area codes "
                      "and mobile prefixes start with 1-9 after the trunk"
                      % nsn[:1])
    details["e164"] = "+49" + nsn
    return _result("phone", raw, "+49" + nsn, errors, warnings, details)


# --------------------------------------------------------------------------
# GDV-07  Personalausweisnummer
# --------------------------------------------------------------------------

def _icao_value(ch):
    return int(ch) if ch.isdigit() else ord(ch) - ord("A") + 10


def validate_personalausweis(raw):
    value = re.sub(r"[\s\-]", "", raw.strip()).upper()
    errors, warnings, details = [], [], {}
    if len(value) != 10:
        errors.append("Personalausweisnummer has 10 characters "
                      "(9 serial + 1 check digit), got %d" % len(value))
        return _result("personalausweis", raw, value, errors)
    if not re.fullmatch(r"[A-Z0-9]{9}\d", value):
        errors.append("shape is 9 alphanumeric characters + 1 check digit")
        return _result("personalausweis", raw, value, errors)
    weights = (7, 3, 1)
    total = sum(_icao_value(ch) * weights[i % 3]
                for i, ch in enumerate(value[:9]))
    expected = total % 10
    details["expected_check_digit"] = expected
    if expected != int(value[9]):
        errors.append("ICAO 9303 check digit mismatch: 7-3-1 weighting "
                      "over the first 9 characters gives %d, the number "
                      "ends in %s" % (expected, value[9]))
    details["note"] = ("structure only — says nothing about whether the "
                       "document exists or is valid; never store ID "
                       "numbers you do not need")
    return _result("personalausweis", raw, value, errors, warnings, details)


# --------------------------------------------------------------------------
# GDV-08  Steuernummer (Finanzamt) — format recognition only
# --------------------------------------------------------------------------

def validate_steuernummer(raw):
    value = raw.strip()
    errors, warnings, details = [], [], {}
    details["format_only"] = True
    compact = re.sub(r"[\s]", "", value)
    if re.fullmatch(r"\d{13}", compact):
        if compact[4] != "0":
            errors.append("13-digit ELSTER scheme (Bundesschema) has a 0 "
                          "as its 5th digit; this value has %s there"
                          % compact[4])
        else:
            details["scheme"] = "13-digit ELSTER (Bundesschema)"
            details["finanzamt"] = compact[0:4]
    elif re.fullmatch(r"\d{2,3}/\d{3,4}/\d{4,5}", compact):
        digits = compact.replace("/", "")
        if len(digits) not in (10, 11):
            errors.append("printed Steuernummer formats carry 10 or 11 "
                          "digits in total, got %d" % len(digits))
        else:
            details["scheme"] = "printed state format (%d digits)" % len(digits)
            details["digits"] = digits
    elif re.fullmatch(r"\d{10,11}", compact):
        warnings.append("10/11 bare digits could be a Steuernummer without "
                        "its slashes — or a mistyped IdNr; the state format "
                        "cannot be recognised without separators or the "
                        "Bundesland")
        details["scheme"] = "unrecognised (bare digits)"
    else:
        errors.append("not a recognised Steuernummer shape: expected the "
                      "13-digit ELSTER form or a printed state format like "
                      "12/345/67890")
    warnings.append("format recognition only — the Steuernummer check "
                    "digit is computed differently per Bundesland and is "
                    "not verified here; do not present this as a validity "
                    "proof")
    return _result("steuernummer", raw, compact, errors, warnings, details)


VALIDATORS = {
    "steuer-id": validate_steuer_id,
    "ust-id": validate_ust_id,
    "iban": validate_iban,
    "bic": validate_bic,
    "plz": validate_plz,
    "phone": validate_phone,
    "personalausweis": validate_personalausweis,
    "steuernummer": validate_steuernummer,
}


def validate(type_, value):
    return VALIDATORS[type_](value)


# --------------------------------------------------------------------------
# detect: which identifier could this value be?
# --------------------------------------------------------------------------

def detect(raw):
    value = raw.strip()
    compact = re.sub(r"[\s\-/().]", "", value).upper()
    candidates = []

    def add(type_):
        if type_ not in [c["type"] for c in candidates]:
            candidates.append(validate(type_, value))

    if re.fullmatch(r"DE\d{20}", compact):
        add("iban")
    elif re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]{11,30}", compact):
        add("iban")
    if re.fullmatch(r"DE\d{9}", compact) or re.fullmatch(r"\d{9}", compact):
        add("ust-id")
    if re.fullmatch(r"\d{11}", compact):
        add("steuer-id")
        add("steuernummer")
    if re.fullmatch(r"\d{13}", compact) or \
            re.fullmatch(r"\d{2,3}/\d{3,4}/\d{4,5}", value.strip()):
        add("steuernummer")
    if re.fullmatch(r"\d{5}", compact):
        add("plz")
    if compact.startswith(("+49", "0049")) or \
            re.fullmatch(r"0\d{6,14}", compact):
        add("phone")
    if re.fullmatch(r"[A-Z]{4}[A-Z]{2}[A-Z0-9]{2}([A-Z0-9]{3})?", compact) \
            and not compact.startswith("DE"):
        add("bic")
    if re.fullmatch(r"[A-Z0-9]{9}\d", compact) and \
            any(ch.isalpha() for ch in compact[:9]):
        add("personalausweis")
    return candidates


# --------------------------------------------------------------------------
# CSV audit
# --------------------------------------------------------------------------

HEADER_HINTS = (
    ("steuer-id", ("steuer-id", "steuerid", "idnr", "identifikationsnummer")),
    ("ust-id", ("ust", "vat", "umsatzsteuer")),
    ("iban", ("iban",)),
    ("bic", ("bic", "swift")),
    ("plz", ("plz", "postleitzahl", "postal", "zip")),
    ("phone", ("telefon", "phone", "handy", "mobil", "tel")),
    ("personalausweis", ("personalausweis", "ausweis")),
    ("steuernummer", ("steuernummer",)),
)


def guess_column_type(header):
    h = header.strip().lower()
    for type_, hints in HEADER_HINTS:
        if any(hint in h for hint in hints):
            return type_
    return None


def audit_csv(path, mapping=None):
    with open(path, newline="", encoding="utf-8-sig") as fh:
        sample = fh.read(8192)
        fh.seek(0)
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
        except csv.Error:
            dialect = csv.excel
        rows = list(csv.DictReader(fh, dialect=dialect))
    if not rows:
        return {"file": path, "rows": 0, "columns": {}}
    headers = list(rows[0].keys())
    mapping = mapping or {}
    columns = {}
    for header in headers:
        type_ = mapping.get(header) or guess_column_type(header)
        if not type_:
            continue
        checked = valid = 0
        problems = []
        for idx, row in enumerate(rows, start=2):  # header is line 1
            cell = (row.get(header) or "").strip()
            if not cell:
                continue
            checked += 1
            result = validate(type_, cell)
            if result["valid"]:
                valid += 1
            else:
                problems.append({
                    "line": idx,
                    "value": cell,
                    "errors": result["errors"],
                })
        columns[header] = {
            "type": type_,
            "checked": checked,
            "valid": valid,
            "invalid": checked - valid,
            "problems": problems,
        }
    return {"file": path, "rows": len(rows), "columns": columns}


# --------------------------------------------------------------------------
# explain
# --------------------------------------------------------------------------

EXPLANATIONS = {
    "steuer-id": (
        "Steuerliche Identifikationsnummer (IdNr, 'Steuer-ID'): 11 digits, "
        "issued once for life by the BZSt. First digit never 0; among the "
        "first 10 digits exactly one digit repeats (twice, or since 2016 "
        "three times but never three in a row); digit 11 is an ISO/IEC 7064 "
        "MOD 11,10 check digit. NOT the Steuernummer and NOT the USt-IdNr — "
        "agents confuse all three."
    ),
    "ust-id": (
        "Umsatzsteuer-Identifikationsnummer (USt-IdNr, VAT ID): DE + 9 "
        "digits, first digit never 0, digit 9 is a MOD 11,10 check digit "
        "over the first 8. Goes on B2B invoices; registration status is "
        "confirmed via VIES/BZSt, never by arithmetic alone."
    ),
    "iban": (
        "German IBAN: DE + 2 check digits + 8-digit BLZ + 10-digit account "
        "number = 22 characters. Mod-97 must give 1. Account numbers are "
        "left-padded with zeros to 10 digits — stripping them breaks the "
        "IBAN."
    ),
    "bic": (
        "BIC (ISO 9362): 4-letter bank code + 2-letter country + 2-char "
        "location + optional 3-char branch (XXX = head office). Inside the "
        "SEPA area the IBAN alone is enough; BIC is still asked for on "
        "many forms."
    ),
    "plz": (
        "Postleitzahl: exactly 5 digits, leading zero is part of the code "
        "(01067 Dresden). Stored as a number in a spreadsheet it loses the "
        "zero and becomes undeliverable — keep it as text."
    ),
    "phone": (
        "German phone: trunk 0 nationally, +49 internationally, and the 0 "
        "is dropped after +49 (+49 30 …, never +49 (0)30 …). Mobiles start "
        "015x/016x/017x; landline area codes are 2-5 digits."
    ),
    "personalausweis": (
        "Personalausweisnummer: 9 alphanumeric characters + 1 check digit "
        "(ICAO 9303, weights 7-3-1, letters A=10..Z=35). Structure only; "
        "treat ID numbers as sensitive data."
    ),
    "steuernummer": (
        "Steuernummer: issued by the local Finanzamt, format depends on "
        "the Bundesland (printed forms like 12/345/67890, 10-11 digits; "
        "13-digit ELSTER Bundesschema with a 0 as 5th digit). Changes when "
        "you move Finanzamt district. Not a VAT ID, not the IdNr. This "
        "tool recognises the format only."
    ),
}


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def _print_result(result):
    mark = "OK  " if result["valid"] else "FAIL"
    print("%s [%s %s] %r -> %s" % (mark, result["rule"], result["type"],
                                   result["input"], result["normalized"]))
    for err in result["errors"]:
        print("     error:   %s" % err)
    for warn in result["warnings"]:
        print("     warning: %s" % warn)
    for key, val in result["details"].items():
        print("     %s: %s" % (key, val))


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="german_data_validation.py",
        description="Validate German identifiers deterministically "
                    "(check digits + structure, no network).")
    sub = parser.add_subparsers(dest="command", required=True)

    p_check = sub.add_parser("check", help="validate one or more values")
    p_check.add_argument("type", choices=TYPES)
    p_check.add_argument("values", nargs="+")
    p_check.add_argument("--json", action="store_true")

    p_detect = sub.add_parser("detect", help="which identifier is this?")
    p_detect.add_argument("value")
    p_detect.add_argument("--json", action="store_true")

    p_format = sub.add_parser("format", help="print the canonical form")
    p_format.add_argument("type", choices=TYPES)
    p_format.add_argument("value")

    p_audit = sub.add_parser("audit", help="audit identifier columns of a CSV")
    p_audit.add_argument("file")
    p_audit.add_argument("--map", dest="mapping", default="",
                         help="col=type,col=type (default: guess from headers)")
    p_audit.add_argument("--json", action="store_true")

    p_explain = sub.add_parser("explain", help="explain an identifier type")
    p_explain.add_argument("type", nargs="?", choices=TYPES)

    args = parser.parse_args(argv)

    if args.command == "check":
        results = [validate(args.type, v) for v in args.values]
        if args.json:
            print(json.dumps(results, ensure_ascii=False, indent=2))
        else:
            for result in results:
                _print_result(result)
        return 0 if all(r["valid"] for r in results) else 1

    if args.command == "detect":
        candidates = detect(args.value)
        if args.json:
            print(json.dumps(candidates, ensure_ascii=False, indent=2))
        elif not candidates:
            print("no German identifier shape recognised for %r" % args.value)
        else:
            for result in candidates:
                _print_result(result)
        return 0 if any(r["valid"] for r in candidates) else 1

    if args.command == "format":
        result = validate(args.type, args.value)
        if not result["valid"]:
            _print_result(result)
            return 1
        print(result["details"].get("formatted",
                                    result["details"].get(
                                        "formatted_international",
                                        result["normalized"])))
        return 0

    if args.command == "audit":
        mapping = {}
        if args.mapping:
            for pair in args.mapping.split(","):
                if "=" not in pair:
                    parser.error("--map expects col=type pairs")
                col, type_ = pair.split("=", 1)
                if type_ not in TYPES:
                    parser.error("unknown type %r in --map" % type_)
                mapping[col.strip()] = type_
        try:
            report = audit_csv(args.file, mapping)
        except OSError as exc:
            print("cannot read %s: %s" % (args.file, exc), file=sys.stderr)
            return 2
        if args.json:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            print("%s: %d data rows" % (report["file"], report["rows"]))
            if not report["columns"]:
                print("no identifier columns recognised — pass --map col=type")
            for header, col in report["columns"].items():
                print("column %r as %s: %d checked, %d valid, %d invalid"
                      % (header, col["type"], col["checked"], col["valid"],
                         col["invalid"]))
                for problem in col["problems"][:20]:
                    print("  line %d: %r — %s"
                          % (problem["line"], problem["value"],
                             "; ".join(problem["errors"])))
                if len(col["problems"]) > 20:
                    print("  … and %d more" % (len(col["problems"]) - 20))
        invalid = sum(c["invalid"] for c in report["columns"].values())
        return 0 if invalid == 0 else 1

    if args.command == "explain":
        if args.type:
            print("%s [%s]\n%s" % (args.type, RULE_CODES[args.type],
                                   EXPLANATIONS[args.type]))
        else:
            for type_ in TYPES:
                print("%s [%s]\n%s\n" % (type_, RULE_CODES[type_],
                                         EXPLANATIONS[type_]))
        return 0

    return 2


if __name__ == "__main__":
    sys.exit(main())
