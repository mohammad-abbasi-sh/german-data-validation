# german-data-validation

**Validate German identifiers with their real check digits — not by
length, not by regex, not by an agent's memory.**

An agent skill (Claude Code / Claude.ai) + Cursor rule + zero-dependency
Python CLI that checks the identifiers German business data actually
runs on:

| Rule | Identifier | Decisive check |
|---|---|---|
| GDV-01 | Steuerliche Identifikationsnummer (Steuer-ID) | §139b AO repetition rule + ISO 7064 MOD 11,10 check digit |
| GDV-02 | USt-IdNr (VAT ID) | `DE` + 9 digits, MOD 11,10 check digit — `DE123456789` fails |
| GDV-03 | IBAN (DE) | mod-97, BLZ + zero-padded account split |
| GDV-04 | BIC | ISO 9362 structure |
| GDV-05 | Postleitzahl | 5 digits, leading zero kept (`01067`) |
| GDV-06 | Phone | trunk `0` vs `+49`, undialable `+49 (0)…` caught, E.164 out |
| GDV-07 | Personalausweisnummer | ICAO 9303 7-3-1 check digit |
| GDV-08 | Steuernummer | format recognition (ELSTER 13-digit, printed state formats) — honestly labelled format-only |

Plus `detect` (which identifier is this value?), canonical
`format`, and an `audit` mode that finds broken identifier columns
in a CSV import — German Excel `;` files included — before ELSTER,
VIES or the bank does.

## Why this exists

Agents validate German identifiers by shape: eleven digits "look
like" a Steuer-ID, `DE` + nine digits "looks like" a VAT ID. But
Germany gives these numbers real arithmetic. Only about 1 in 279
random 11-digit strings can be a Steuer-ID — the repetition rule and
check digit reject the rest, including every sequential placeholder
an agent invents. The three tax numbers (IdNr, Steuernummer,
USt-IdNr) are also routinely confused, and they are not
interchangeable on an invoice.

Libraries and fragments exist — single-type IBAN packages, a
Steuer-ID tool inside general MCP servers, paid one-identifier
skills. What was missing is the unified, skill-shaped version: one
deterministic tool an agent runs the same way in Claude Code,
Claude.ai, Cursor, Windsurf, Cline or Continue, with the confusion
table and the hard rules (never edit a check digit to make a value
pass; well-formed ≠ registered) built in. It is the German sibling
of [turkish-data-validation](https://github.com/mohammad-abbasi-sh/turkish-data-validation)
and complements [german-format-check](https://github.com/mohammad-abbasi-sh/german-format-check),
which audits German *prose* formatting; this one audits structured
*fields*.

## Before / after

```console
$ python3 german_data_validation.py check ust-id DE123456789
FAIL [GDV-02 ust-id] 'DE123456789' -> DE123456789
     error:   check digit mismatch: MOD 11,10 over the first 8 digits gives 8, the number ends in 9 …

$ python3 german_data_validation.py check steuer-id 86095742719
OK   [GDV-01 steuer-id] '86095742719' -> 86095742719
     repeated_digit: 7
     formatted: 86 095 742 719

$ python3 german_data_validation.py check phone "+49 (0)30 901820"
FAIL [GDV-06 phone] '+49 (0)30 901820' -> +4930901820
     error:   '(0)' trunk in parentheses combined with a country code is not dialable …

$ python3 german_data_validation.py audit kunden.csv
kunden.csv: 2 data rows
column 'Steuer-ID' as steuer-id: 2 checked, 1 valid, 1 invalid
  line 3: '86095742718' — check digit mismatch …
column 'PLZ' as plz: 2 checked, 1 valid, 1 invalid
  line 3: '1067' — PLZ is exactly 5 digits (leading zero included, e.g. 01067 Dresden) …
```

## Install

### Claude Code

```bash
git clone https://github.com/mohammad-abbasi-sh/german-data-validation
cp -r german-data-validation/skills/german-data-validation ~/.claude/skills/
```

Or keep the folder inside your project at
`.claude/skills/german-data-validation/`.

### Claude.ai

Upload `german-data-validation-skill.zip` (built from
`skills/german-data-validation/`) under Settings → Capabilities →
Skills.

### Cursor

Copy `cursor/german-data-validation.mdc` into `.muse/rules/` and
keep the `skills/` folder in the repo so the rule can call the
script. Windsurf, Cline and Continue instructions:
[`cursor/README.md`](cursor/README.md).

### Just the CLI

No install, no dependencies (Python 3.8+ stdlib):

```bash
python3 skills/german-data-validation/scripts/german_data_validation.py check iban "DE89 3704 0044 0532 0130 00"
python3 skills/german-data-validation/scripts/german_data_validation.py detect 86095742719
python3 skills/german-data-validation/scripts/german_data_validation.py format phone 01712345678
python3 skills/german-data-validation/scripts/german_data_validation.py audit kunden.csv --map "Kundennummer=steuer-id"
python3 skills/german-data-validation/scripts/german_data_validation.py explain
```

`--json` on `check` / `detect` / `audit`; exit codes `0` valid,
`1` invalid found, `2` usage error.

## Honest limits

- **Well-formed ≠ issued.** Arithmetic cannot confirm that a
  Steuer-ID was assigned, a USt-IdNr is registered (use VIES/BZSt),
  or an IBAN exists (ask the bank).
- **Steuernummer is format-only.** Its check digit differs per
  Bundesland; GDV-08 recognises the shape and says so, instead of
  implementing one state's method and misjudging another's.
- **PLZ assignment** needs the Deutsche Post directory; GDV-05
  checks format and Leitregion.
- **Non-DE IBANs** get the mod-97 check only, with a warning.
- **Phone area-code splitting** for formatting covers unambiguous
  big-city codes; otherwise the number is printed whole rather than
  guessed.

## Tests

40 tests, published vectors where they exist (official IdNr worked
examples incl. the post-2016 triple-repeat case, the ELSTER test
number, the documentation IBAN, a published Personalausweisnummer
example):

```bash
python3 -m pytest tests/ -q
```

## Roadmap

- Steuernummer check digits per Bundesland (each method verified
  against its state specification before it ships).
- BLZ → bank name lookup from the Bundesbank directory (offline
  snapshot, dated).
- Rentenversicherungsnummer and Handelsregister (HRA/HRB) formats.
- MCP server wrapper, if there is demand — the CLI's `--json`
  contract is already tool-shaped.

## License

MIT © 2026 Mohammad Abbasi
