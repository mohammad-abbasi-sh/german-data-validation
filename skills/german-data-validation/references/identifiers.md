# German identifiers — structure, algorithms, sources

Every rule below is implemented in `scripts/german_data_validation.py`
and covered by the test suite. A passing check always means
*well-formed*, never *issued or registered*.

## GDV-01 Steuerliche Identifikationsnummer (IdNr / Steuer-ID)

- 11 digits. Issued by the Bundeszentralamt für Steuern (BZSt),
  assigned once and kept for life (§139b AO).
- First digit is never `0`. Leading-zero numbers exist only as test
  numbers (the ELSTER specification's own test number is
  `02476291358` — correct check digit, still not an issued IdNr).
- **Repetition rule:** among the first 10 digits exactly one digit
  value repeats — twice, or (since 2016) three times, with the three
  occurrences never standing directly next to each other. All other
  digits occur once; one digit (two in the triple case) is absent.
- **Check digit:** digit 11, ISO/IEC 7064 MOD 11,10 over the first 10:

  ```
  product = 10
  for digit in first_ten:
      total = (digit + product) mod 10;  if total == 0: total = 10
      product = (2 * total) mod 11
  check = 11 - product;  if check == 10: check = 0
  ```

- Worked examples from the official IdNr concept document:
  `86095742719` (7 repeats), `47036892816` (8 repeats),
  `65929970489` (9 three times, two of them adjacent — legal).
- Display grouping: `86 095 742 719` (2-3-3-3).
- Only about 1 in 279 random 11-digit strings can be an IdNr — the
  repetition rule plus check digit is a strong typo filter.

## GDV-02 Umsatzsteuer-Identifikationsnummer (USt-IdNr)

- `DE` + 9 digits (§27a UStG), first digit never `0`.
- Digit 9 is a MOD 11,10 check digit over the first 8 (same
  procedure as GDV-01). The placeholder `DE123456789` fails: the
  expected check digit over `12345678` is `8`.
- A bare 9-digit value is checked but warned about: without the `DE`
  prefix it is routinely confused with a Steuernummer.
- Arithmetic cannot confirm registration. Authoritative status:
  VIES (EU) or the BZSt eVatR confirmation service.

## GDV-03 IBAN (Germany)

- `DE` + 2 check digits + 8-digit BLZ (Bankleitzahl) + 10-digit
  account number = 22 characters (ISO 13616).
- Mod-97 over the rearranged number must equal 1.
- Account numbers shorter than 10 digits are left-padded with zeros
  inside the IBAN; stripping the zeros produces a different, invalid
  IBAN.
- Example (the long-standing documentation example):
  `DE89 3704 0044 0532 0130 00` → BLZ `37040044`, account `0532013000`.
- Non-DE IBANs get the mod-97 check only, with a warning — country
  length/structure tables are out of scope for this skill.

## GDV-04 BIC

- ISO 9362: `BBBB CC LL [BBB]` — 4-letter bank code, 2-letter
  country, 2-character location, optional 3-character branch.
  8 characters = head office; branch `XXX` also means head office.
- Example: `COBADEHDXXX`.
- A non-`DE` country segment is valid BIC shape but flagged, because
  in German master data it usually means a foreign bank was pasted in.

## GDV-05 Postleitzahl (PLZ)

- Exactly 5 digits; the leading zero is significant (`01067`
  Dresden, `04109` Leipzig). The first digit is the Leitregion
  (roughly: 0 Saxony/Thuringia area, 1 Berlin/Brandenburg, 2
  Hamburg/Schleswig-Holstein, 3–5 NRW/Hesse/Rhineland-Palatinate
  belt, 6 Hesse/Rhine-Main/Saarland, 7 Baden-Württemberg, 8–9
  Bavaria).
- `D-10115` is pre-1993 style and warned about.
- Format + region only: whether a specific PLZ is assigned needs the
  Deutsche Post directory. The classic data bug is numeric storage
  eating the leading zero (`01067` → `1067`).

## GDV-06 Phone numbers

- National: trunk `0` + area/mobile prefix + subscriber.
  International: `+49` (or `0049`) + the same **without** the `0`.
  `+49 (0)30 …` combines both and is not dialable as written — the
  single most common German phone bug in signatures and `tel:` links.
- Mobiles: `015x`, `016x`, `017x` prefixes, 7–8 subscriber digits.
- Landlines: area codes of 2–5 digits (`030` Berlin, `089` München,
  `0221` Köln, …). Formatting splits only unambiguous big-city codes;
  otherwise the national part is printed whole rather than guessed.
- Normalised output is E.164 (`+491712345678`).

## GDV-07 Personalausweisnummer

- 10 characters: 9 alphanumeric serial + 1 check digit.
- Check digit per ICAO 9303: character values digits as-is, letters
  A=10 … Z=35, weights 7-3-1 repeating, sum mod 10.
- Example: `T220001293` (weighted sum 233 → check digit 3).
- Structure only. Treat ID numbers as sensitive personal data.

## GDV-08 Steuernummer (Finanzamt) — format only

- Issued by the local Finanzamt; the printed format depends on the
  Bundesland, e.g. `12/345/67890` (10 digits) or `123/456/78901`
  (11 digits). The electronic ELSTER form is the 13-digit
  Bundesschema, recognisable by the `0` as its 5th digit.
- The check-digit procedure differs per Bundesland (several methods
  exist). This skill deliberately recognises the format and warns,
  instead of implementing one state's method and silently
  misjudging another state's numbers.
- Not a VAT ID and not the IdNr. If a counterparty sends a slashed
  number where a USt-IdNr was requested, this is what they sent.
