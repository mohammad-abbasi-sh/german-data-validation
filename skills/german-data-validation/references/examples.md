# Before / after — failures this skill catches

All values below are published examples or synthetic; no real
personal data.

## 1. The placeholder VAT ID on an invoice

```
$ check ust-id DE123456789
FAIL [GDV-02 ust-id] 'DE123456789' -> DE123456789
     error: check digit mismatch: MOD 11,10 over the first 8 digits
            gives 8, the number ends in 9
```

`DE123456789` is what a template, a test fixture or an agent invents.
It has the right shape and the wrong check digit. On a B2B invoice it
fails the customer's VIES check and can cost the reverse-charge
treatment. The fix is never "change the 9 to an 8" — it is "get the
real USt-IdNr from the counterparty".

## 2. Eleven digits that are not a Steuer-ID

```
$ check steuer-id 12345678903
FAIL [GDV-01 steuer-id] '12345678903'
     error: §139b AO repetition rule violated: among the first 10
            digits exactly one digit must repeat …
```

Sequential or invented numbers fail the repetition rule before the
check digit is even consulted. A transposed digit in a real IdNr
(`86095742179` instead of `86095742719`) fails the MOD 11,10 check.

## 3. The Steuernummer sent as a VAT ID

```
$ check ust-id 12/345/67890        # wrong tool for this value
$ detect 12/345/67890
OK   [GDV-08 steuernummer] '12/345/67890'
     scheme: printed state format (10 digits)
     warning: format recognition only …
```

Slashes mean Finanzamt Steuernummer. It satisfies the domestic
invoice requirement as an alternative, but it is not valid for
intra-EU supplies and VIES will reject it.

## 4. The PLZ that Excel ate

```
$ check plz 1067
FAIL [GDV-05 plz] '1067'
     error: PLZ is exactly 5 digits (leading zero included,
            e.g. 01067 Dresden)
```

`01067` stored in a numeric cell becomes `1067`. In a CSV audit this
shows up as a column of 4-digit "PLZ" for every eastern address.
Store PLZ as text; quote it in CSV exports.

## 5. The undialable phone number

```
$ check phone "+49 (0)30 901820"
FAIL [GDV-06 phone]
     error: '(0)' trunk in parentheses combined with a country code
            is not dialable — write +49 30 … or 030 …
```

Common in email signatures, imprint pages and `tel:` links copied
from a template. International form drops the trunk:
`+49 30 901820`, E.164 `+4930901820`.

## 6. The IBAN with stripped account zeros

```
$ check iban DE89370400445320130000   # account zeros "cleaned up"
FAIL … mod-97 check failed / wrong length
```

The account part of a German IBAN is always 10 digits, zero-padded
(`0532013000`). "Cleaning" the zeros breaks length and checksum.

## 7. Auditing an import before ELSTER does

```
$ audit kunden.csv
kunden.csv: 2 data rows
column 'Steuer-ID' as steuer-id: 2 checked, 1 valid, 1 invalid
  line 3: '86095742718' — check digit mismatch …
column 'IBAN' as iban: 2 checked, 1 valid, 1 invalid
  line 3: 'DE89370400440532013001' — mod-97 check failed …
column 'PLZ' as plz: 2 checked, 1 valid, 1 invalid
  line 3: '1067' — PLZ is exactly 5 digits …
```

German Excel exports (`;` delimiter) are sniffed automatically;
identifier columns are guessed from headers or pinned with
`--map col=type`. Exit code 1 makes it usable as a pre-import gate.
