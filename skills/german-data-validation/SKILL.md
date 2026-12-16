---
name: german-data-validation
description: Validate German identifiers deterministically instead of guessing — Steuerliche Identifikationsnummer (Steuer-ID / IdNr, 11 digits, §139b AO repetition rule + ISO 7064 MOD 11,10 check digit), USt-IdNr VAT ID (DE + 9 digits with check digit, so DE123456789 is caught), German IBAN (mod-97, BLZ + account split), BIC, Postleitzahl (leading zero is legal, 01067), German phone numbers (trunk 0 vs +49, the undialable +49 (0)30 pattern, mobile vs landline, E.164), Personalausweisnummer (ICAO 7-3-1 check digit), and Steuernummer format recognition (ELSTER 13-digit and printed state formats). Includes detect (which identifier is this value?), canonical formatting, and a CSV audit for identifier columns. Use when an agent writes, imports, cleans or reviews German customer, invoice, HR or form data — or whenever a German tax number, IBAN, PLZ or phone number must be checked before it is stored, printed on an invoice, or sent to ELSTER/VIES/a bank. Never validate these by length or regex alone.
---

# German data validation — check the check digit, not the length

Agents validate German identifiers the way they validate everything:
by shape. Eleven digits "look like" a Steuer-ID, `DE` + nine digits
"looks like" a VAT ID, a PLZ stored as a number quietly loses its
leading zero. Germany gives almost every identifier a real check
digit or a hard structural rule — a value that fails it is certainly
wrong, and no regex will tell you. The three tax numbers are also
routinely confused with each other, and they are not interchangeable
on an invoice.

This skill is the deterministic check: one zero-dependency stdlib
tool, 8 identifier types (GDV-01..GDV-08), each with the actual
algorithm, a `detect` mode for unknown values, canonical formatting,
and a CSV audit that finds the broken rows in an import before
ELSTER, VIES or the bank does.

| Rule | Type | The check that actually decides |
|---|---|---|
| GDV-01 | `steuer-id` | 11 digits, first ≠ 0, §139b AO repetition rule (exactly one digit repeats in the first 10 — twice, or since 2016 three times, never three in a row), ISO/IEC 7064 MOD 11,10 check digit |
| GDV-02 | `ust-id` | `DE` + 9 digits, first ≠ 0, MOD 11,10 check digit over the first 8 — `DE123456789` fails here |
| GDV-03 | `iban` | DE = 22 chars, mod-97 = 1, split into BLZ (8) + account (10, zero-padded) |
| GDV-04 | `bic` | ISO 9362 shape: 4-letter bank + 2-letter country + 2-char location + optional 3-char branch |
| GDV-05 | `plz` | Exactly 5 digits; leading zero is part of the code (`01067` Dresden); `D-` prefix is obsolete |
| GDV-06 | `phone` | Trunk `0` nationally, `+49` internationally, `0` dropped after `+49` — `+49 (0)30 …` is undialable; mobile `015x/016x/017x` vs landline; E.164 output |
| GDV-07 | `personalausweis` | 9 alphanumeric + ICAO 9303 check digit (weights 7-3-1, A=10…Z=35) |
| GDV-08 | `steuernummer` | Format recognition only: 13-digit ELSTER scheme (5th digit 0) and printed state formats (`12/345/67890`). The check digit differs per Bundesland and is **not** guessed |

## The confusion this skill exists to stop

| | Steuer-IdNr (GDV-01) | Steuernummer (GDV-08) | USt-IdNr (GDV-02) |
|---|---|---|---|
| Shape | 11 digits | 10–11 digits with slashes, or 13-digit ELSTER | `DE` + 9 digits |
| Issued by | BZSt, once, for life | Local Finanzamt; changes when you move district | BZSt on application |
| Belongs on | Lohnsteuer, ELSTER profile, employer paperwork | Domestic tax correspondence, invoices (alternative to USt-IdNr) | B2B invoices, mandatory for intra-EU supplies |
| Check digit | MOD 11,10 + repetition rule | State-specific | MOD 11,10 |

If a customer sends a number with slashes when you asked for the VAT
ID, they sent the Steuernummer. If an 11-digit number fails the
repetition rule, it is not an IdNr no matter how official it looks.

## Workflow

1. **Unknown value?** Run `detect` first — it reports every German
   identifier shape the value could be, with validity for each.
2. **Known type?** Run `check TYPE VALUE`. Read the error text: it
   names the exact rule that failed and, for check digits, the digit
   that was expected. A mismatch means a typo/transposition in the
   source data — go back to the source document, never "fix" the
   check digit to make it pass.
3. **Importing a file?** Run `audit file.csv`. Identifier columns are
   guessed from headers (German Excel `;` files included) or pinned
   with `--map col=type`. Fix rows by line number before import.
4. **Writing a value out?** Run `format TYPE VALUE` for the canonical
   grouping (IBAN in 4s, IdNr as `86 095 742 719`, phone as
   `+49 30 901820`).
5. **State the limit.** A passing check means *well-formed*, never
   *issued/registered/belonging to this person*. Registration status
   for a USt-IdNr comes from VIES/BZSt; an IBAN's existence from the
   bank. Say so when it matters.

## Commands

```bash
python3 scripts/german_data_validation.py check steuer-id 86095742719
python3 scripts/german_data_validation.py check ust-id DE123456789   # fails: check digit
python3 scripts/german_data_validation.py check iban "DE89 3704 0044 0532 0130 00"
python3 scripts/german_data_validation.py detect 86095742719
python3 scripts/german_data_validation.py format phone 01712345678
python3 scripts/german_data_validation.py audit kunden.csv
python3 scripts/german_data_validation.py audit kunden.csv --map "Kundennummer=steuer-id"
python3 scripts/german_data_validation.py explain steuer-id
```

Add `--json` to `check`, `detect` and `audit` for machine-readable
output. Exit codes: `0` valid/clean, `1` invalid values found,
`2` usage error — safe to wire into CI or a pre-import hook.

## Hard rules for the agent

- **Never validate by length or regex alone** when a check digit
  exists (GDV-01, GDV-02, GDV-03, GDV-07). Run the tool.
- **Never repair a failing identifier by editing its check digit.**
  The error is in the data; the expected-digit output is a diagnostic
  for finding the typo, not a correction to ship.
- **Never present Steuernummer format recognition as validity.**
  GDV-08 recognises the shape; the state check digit is not verified.
- **PLZ is text, not a number.** `01067` in a numeric spreadsheet
  cell becomes `1067` and undeliverable. Quote it in CSVs.
- **Phone numbers for international use carry `+49` and no trunk 0.**
  `+49 (0)…` in a signature, invoice or `tel:` link is a bug.
- **ID numbers are sensitive.** Validate what you must, store only
  what the task needs, and never echo a full Personalausweisnummer
  or Steuer-IdNr into logs, tickets or chat summaries unnecessarily.
- **No network, no guessing.** The tool is offline arithmetic. If a
  question needs registration status (VIES, bank, BZSt), say that
  explicitly instead of implying the arithmetic answered it.

## References

- `references/identifiers.md` — per-type structure, algorithms,
  worked examples, and where each rule comes from.
- `references/examples.md` — before/after examples of the failures
  this skill catches in real data.
