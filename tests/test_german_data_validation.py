"""Tests for german_data_validation.

Published vectors used here:
- Steuer-IdNr 86095742719 / 47036892816 / 65929970489 — worked examples
  from the official IdNr concept document (§139b AO); 65929970489 is the
  post-2016 triple-repeat case. 02476291358 is the official test number
  (leading zero) from the ELSTER specification.
- IBAN DE89370400440532013000 — the long-standing Wikipedia example.
- Personalausweis T220001293 — published redaction-policy example.
- USt-IdNr valid case is synthetic: DE123456788 is DE12345678 plus the
  MOD 11,10 check digit 8 computed by the documented algorithm; the
  placeholder DE123456789 must fail.
"""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "german-data-validation" / "scripts" / \
    "german_data_validation.py"

spec = importlib.util.spec_from_file_location("gdv", SCRIPT)
gdv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gdv)


def run_cli(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *args],
                          capture_output=True, text=True)


# ---------------------------------------------------------------- GDV-01

def test_steuer_id_published_examples_valid():
    for value in ("86095742719", "47036892816", "65929970489"):
        result = gdv.validate("steuer-id", value)
        assert result["valid"], (value, result["errors"])


def test_steuer_id_grouped_input_accepted():
    result = gdv.validate("steuer-id", "86 095 742 719")
    assert result["valid"]
    assert result["normalized"] == "86095742719"


def test_steuer_id_wrong_check_digit():
    result = gdv.validate("steuer-id", "86095742718")
    assert not result["valid"]
    assert result["details"]["expected_check_digit"] == 9


def test_steuer_id_official_test_number_rejected_for_leading_zero():
    result = gdv.validate("steuer-id", "02476291358")
    assert not result["valid"]
    # check digit itself is correct; only the leading zero fails
    assert result["details"]["expected_check_digit"] == 8
    assert any("first digit is 0" in e for e in result["errors"])


def test_steuer_id_repetition_rule_no_repeat():
    base = "1234567890"  # no digit repeats
    value = base + str(gdv.mod_11_10_check_digit(base))
    result = gdv.validate("steuer-id", value)
    assert not result["valid"]
    assert any("repetition rule" in e for e in result["errors"])


def test_steuer_id_repetition_rule_two_pairs():
    base = "1123456789"  # 1 repeats and ... only 1? use explicit two pairs
    base = "1122334567"
    value = base + str(gdv.mod_11_10_check_digit(base))
    result = gdv.validate("steuer-id", value)
    assert not result["valid"]
    assert any("repetition rule" in e for e in result["errors"])


def test_steuer_id_triple_consecutive_rejected():
    base = "1112345678"  # three 1s in a row
    value = base + str(gdv.mod_11_10_check_digit(base))
    result = gdv.validate("steuer-id", value)
    assert not result["valid"]
    assert any("consecutively" in e for e in result["errors"])


def test_steuer_id_wrong_length_and_letters():
    assert not gdv.validate("steuer-id", "8609574271")["valid"]
    result = gdv.validate("steuer-id", "12/345/67890")
    assert not result["valid"]
    assert any("Steuernummer" in e for e in result["errors"])


# ---------------------------------------------------------------- GDV-02

def test_ust_id_synthetic_valid():
    result = gdv.validate("ust-id", "DE123456788")
    assert result["valid"], result["errors"]


def test_ust_id_placeholder_fails_check_digit():
    result = gdv.validate("ust-id", "DE123456789")
    assert not result["valid"]
    assert result["details"]["expected_check_digit"] == 8


def test_ust_id_missing_prefix_warns_but_checks():
    result = gdv.validate("ust-id", "123456788")
    assert result["valid"]
    assert result["normalized"] == "DE123456788"
    assert any("missing DE" in w for w in result["warnings"])


def test_ust_id_leading_zero_and_length():
    assert not gdv.validate("ust-id", "DE012345678")["valid"]
    assert not gdv.validate("ust-id", "DE12345678")["valid"]
    assert not gdv.validate("ust-id", "ATU12345678")["valid"]


# ---------------------------------------------------------------- GDV-03

def test_iban_wikipedia_example_valid():
    result = gdv.validate("iban", "DE89 3704 0044 0532 0130 00")
    assert result["valid"], result["errors"]
    assert result["details"]["blz"] == "37040044"
    assert result["details"]["konto"] == "0532013000"
    assert result["details"]["formatted"] == "DE89 3704 0044 0532 0130 00"


def test_iban_transposed_digits_fail_mod97():
    result = gdv.validate("iban", "DE89370400440532013001")
    assert not result["valid"]
    assert any("mod-97" in e for e in result["errors"])


def test_iban_wrong_length_and_letters_in_bban():
    assert not gdv.validate("iban", "DE8937040044053201300")["valid"]
    assert not gdv.validate("iban", "DE8937040044053201300A")["valid"]


def test_iban_non_de_mod97_only():
    # AT example IBAN from ISO 13616 documentation
    result = gdv.validate("iban", "AT611904300234573201")
    assert result["valid"]
    assert any("non-DE" in w for w in result["warnings"])


# ---------------------------------------------------------------- GDV-04

def test_bic_valid_8_and_11():
    assert gdv.validate("bic", "COBADEHD")["valid"]
    result = gdv.validate("bic", "cobadehdxxx")
    assert result["valid"]
    assert result["normalized"] == "COBADEHDXXX"
    assert result["details"]["country"] == "DE"


def test_bic_invalid_shapes():
    assert not gdv.validate("bic", "COBADEH")["valid"]       # 7 chars
    assert not gdv.validate("bic", "COBADEHDXX")["valid"]    # 10 chars
    assert not gdv.validate("bic", "C1BADEHD")["valid"]      # digit in bank code


def test_bic_non_de_warns():
    result = gdv.validate("bic", "ABNANL2A")
    assert result["valid"]
    assert any("not DE" in w for w in result["warnings"])


# ---------------------------------------------------------------- GDV-05

def test_plz_valid_including_leading_zero():
    assert gdv.validate("plz", "10115")["valid"]
    result = gdv.validate("plz", "01067")
    assert result["valid"]
    assert "Sachsen" in result["details"]["leitregion"]
    assert gdv.validate("plz", "80331")["valid"]


def test_plz_invalid():
    assert not gdv.validate("plz", "1067")["valid"]    # zero eaten by Excel
    assert not gdv.validate("plz", "00000")["valid"]
    assert not gdv.validate("plz", "101156")["valid"]


def test_plz_obsolete_d_prefix_warns():
    result = gdv.validate("plz", "D-10115")
    assert result["valid"]
    assert result["normalized"] == "10115"
    assert result["warnings"]


# ---------------------------------------------------------------- GDV-06

def test_phone_mobile_national_and_international():
    for value in ("0171 2345678", "+49 171 2345678", "00491712345678"):
        result = gdv.validate("phone", value)
        assert result["valid"], (value, result["errors"])
        assert result["normalized"] == "+491712345678"
        assert result["details"]["kind"] == "mobile"


def test_phone_landline_berlin():
    result = gdv.validate("phone", "030 901820")
    assert result["valid"]
    assert result["details"]["area"] == "Berlin"
    assert result["details"]["formatted_international"] == "+49 30 901820"


def test_phone_trunk_in_parentheses_rejected():
    result = gdv.validate("phone", "+49 (0)171 2345678")
    assert not result["valid"]
    assert any("(0)" in e for e in result["errors"])


def test_phone_double_trunk_and_bare_and_foreign():
    assert not gdv.validate("phone", "+49 030 901820")["valid"]
    assert not gdv.validate("phone", "1712345678")["valid"]
    assert not gdv.validate("phone", "+43 1 2345678")["valid"]
    assert not gdv.validate("phone", "0171 23")["valid"]


# ---------------------------------------------------------------- GDV-07

def test_personalausweis_published_example():
    result = gdv.validate("personalausweis", "T220001293")
    assert result["valid"], result["errors"]


def test_personalausweis_wrong_check_digit():
    result = gdv.validate("personalausweis", "T220001294")
    assert not result["valid"]
    assert result["details"]["expected_check_digit"] == 3


def test_personalausweis_shape():
    assert not gdv.validate("personalausweis", "T22000129")["valid"]
    assert not gdv.validate("personalausweis", "T22000129A")["valid"]


# ---------------------------------------------------------------- GDV-08

def test_steuernummer_elster_13_digit():
    result = gdv.validate("steuernummer", "5123081234567")
    assert result["valid"], result["errors"]
    assert result["details"]["format_only"] is True
    bad = gdv.validate("steuernummer", "5123181234567")  # 5th digit != 0
    assert not bad["valid"]


def test_steuernummer_printed_formats():
    assert gdv.validate("steuernummer", "12/345/67890")["valid"]
    assert gdv.validate("steuernummer", "123/456/78901")["valid"]
    assert not gdv.validate("steuernummer", "1234/56/789")["valid"]


def test_steuernummer_always_warns_format_only():
    result = gdv.validate("steuernummer", "12/345/67890")
    assert any("format recognition only" in w for w in result["warnings"])


# ---------------------------------------------------------------- detect

def test_detect_steuer_id_also_offers_steuernummer():
    types = [c["type"] for c in gdv.detect("86095742719")]
    assert types[0] == "steuer-id"
    assert "steuernummer" in types


def test_detect_iban_ust_plz_phone_bic():
    assert gdv.detect("DE89370400440532013000")[0]["type"] == "iban"
    assert gdv.detect("DE123456788")[0]["type"] == "ust-id"
    assert gdv.detect("01067")[0]["type"] == "plz"
    assert gdv.detect("+49 171 2345678")[0]["type"] == "phone"
    assert gdv.detect("COBADEHDXXX")[0]["type"] == "bic"
    assert gdv.detect("hello") == []


# ---------------------------------------------------------------- audit

def test_audit_csv_semicolon_german_excel(tmp_path):
    csv_file = tmp_path / "kunden.csv"
    csv_file.write_text(
        "Name;Steuer-ID;IBAN;PLZ\n"
        "Beispiel A;86095742719;DE89370400440532013000;10115\n"
        "Beispiel B;86095742718;DE89370400440532013001;1067\n",
        encoding="utf-8")
    report = gdv.audit_csv(str(csv_file))
    assert report["rows"] == 2
    assert report["columns"]["Steuer-ID"]["invalid"] == 1
    assert report["columns"]["IBAN"]["invalid"] == 1
    assert report["columns"]["PLZ"]["invalid"] == 1
    problem = report["columns"]["PLZ"]["problems"][0]
    assert problem["line"] == 3
    assert problem["value"] == "1067"


def test_audit_csv_explicit_mapping(tmp_path):
    csv_file = tmp_path / "x.csv"
    csv_file.write_text("col1\nDE123456789\nDE123456788\n", encoding="utf-8")
    report = gdv.audit_csv(str(csv_file), {"col1": "ust-id"})
    assert report["columns"]["col1"]["checked"] == 2
    assert report["columns"]["col1"]["invalid"] == 1


# ---------------------------------------------------------------- CLI

def test_cli_check_exit_codes():
    assert run_cli("check", "steuer-id", "86095742719").returncode == 0
    assert run_cli("check", "steuer-id", "86095742718").returncode == 1
    assert run_cli("check", "nope", "x").returncode == 2


def test_cli_json_output():
    proc = run_cli("check", "--json", "iban", "DE89370400440532013000")
    # argparse puts --json after subcommand; also accept before values
    if proc.returncode == 2:
        proc = run_cli("check", "iban", "DE89370400440532013000", "--json")
    data = json.loads(proc.stdout)
    assert data[0]["valid"] is True
    assert data[0]["rule"] == "GDV-03"


def test_cli_format_and_explain():
    proc = run_cli("format", "iban", "DE89370400440532013000")
    assert proc.returncode == 0
    assert proc.stdout.strip() == "DE89 3704 0044 0532 0130 00"
    proc = run_cli("explain", "steuer-id")
    assert proc.returncode == 0
    assert "MOD 11,10" in proc.stdout


def test_cli_audit_exit_code(tmp_path):
    csv_file = tmp_path / "kunden.csv"
    csv_file.write_text("PLZ\n10115\n1067\n", encoding="utf-8")
    assert run_cli("audit", str(csv_file)).returncode == 1
    csv_file.write_text("PLZ\n10115\n01067\n", encoding="utf-8")
    assert run_cli("audit", str(csv_file)).returncode == 0
