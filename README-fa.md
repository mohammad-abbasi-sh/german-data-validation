# اعتبارسنجی داده‌های آلمانی (german-data-validation)

**شناسه‌های آلمانی را با رقم کنترلی واقعی‌شان بررسی کن — نه با طول، نه با regex، نه با حافظهٔ ایجنت.**

یک اسکیل ایجنت (Claude Code / Claude.ai) + قانون کرسر + ابزار خط فرمان پایتون بدون هیچ وابستگی، برای شناسه‌هایی که داده‌های کسب‌وکار آلمانی واقعاً با آن‌ها کار می‌کند:

| قانون | شناسه | بررسی تعیین‌کننده |
|---|---|---|
| GDV-01 | شماره شناسایی مالیاتی (Steuer-ID) | قانون تکرار §139b AO + رقم کنترلی ISO 7064 MOD 11,10 |
| GDV-02 | شماره مالیات بر ارزش افزوده (USt-IdNr) | `DE` + ۹ رقم با رقم کنترلی — `DE123456789` رد می‌شود |
| GDV-03 | شبای آلمانی (IBAN) | mod-97 و تفکیک BLZ و شماره حساب |
| GDV-04 | BIC | ساختار ISO 9362 |
| GDV-05 | کد پستی (PLZ) | ۵ رقم، صفر اول جزئی از کد است (`01067`) |
| GDV-06 | تلفن | صفر پیش‌شماره در برابر `+49`؛ الگوی غیرقابل شماره‌گیری `+49 (0)…` گرفته می‌شود |
| GDV-07 | شماره کارت شناسایی (Personalausweis) | رقم کنترلی ICAO 9303 |
| GDV-08 | شماره مالیاتی اداره مالیات (Steuernummer) | فقط تشخیص قالب (ELSTER و قالب‌های ایالتی) — صادقانه برچسب خورده |

به‌علاوه: `detect` (این مقدار چه شناسه‌ای است؟)، قالب‌بندی استاندارد با `format`، و `audit` برای پیدا کردن ستون‌های خراب در فایل CSV وارداتی — شامل فایل‌های اکسل آلمانی با جداکنندهٔ `;`.

## چرا ساخته شد؟

ایجنت‌ها شناسه‌های آلمانی را با «شکل» بررسی می‌کنند: یازده رقم «شبیه» Steuer-ID است و `DE` + نه رقم «شبیه» شماره VAT. اما آلمان به این شماره‌ها ریاضی واقعی داده است: فقط حدود ۱ از هر ۲۷۹ رشتهٔ یازده‌رقمی تصادفی می‌تواند Steuer-ID باشد — قانون تکرار و رقم کنترلی بقیه را رد می‌کنند، از جمله همهٔ شماره‌های ساختگی و ترتیبی که ایجنت از خودش می‌سازد. سه شمارهٔ مالیاتی (IdNr و Steuernummer و USt-IdNr) هم مدام با هم اشتباه گرفته می‌شوند و روی فاکتور جای هم را نمی‌گیرند.

کتابخانه‌ها و تکه‌ابزارها وجود دارند — پکیج‌های تک‌منظورهٔ IBAN، ابزار Steuer-ID داخل سرورهای MCP عمومی، اسکیل‌های پولی تک‌شناسه‌ای. چیزی که نبود نسخهٔ یکپارچه و اسکیل‌شکل بود: یک ابزار قطعی که ایجنت در Claude Code و Claude.ai و Cursor و Windsurf و Cline و Continue یکسان اجراش کند، با جدول اشتباه‌های رایج و قوانین سخت (هرگز رقم کنترلی را ویرایش نکن تا مقدار پاس شود؛ خوش‌قالب بودن یعنی ثبت‌شده بودن نیست). این پروژه خواهر آلمانی [turkish-data-validation](https://github.com/mohammad-abbasi-sh/turkish-data-validation) است و مکمل [german-format-check](https://github.com/mohammad-abbasi-sh/german-format-check) که قالب‌بندی متن آلمانی را بررسی می‌کند؛ این یکی فیلدهای ساخت‌یافته را بررسی می‌کند.

## نصب

### Claude Code

```bash
git clone https://github.com/mohammad-abbasi-sh/german-data-validation
cp -r german-data-validation/skills/german-data-validation ~/.claude/skills/
```

### Claude.ai

فایل `german-data-validation-skill.zip` را در Settings ← Capabilities ← Skills آپلود کن.

### Cursor و بقیه

فایل `cursor/german-data-validation.mdc` را در `.muse/rules/` کپی کن؛ راهنمای Windsurf و Cline و Continue در [`cursor/README.md`](cursor/README.md) است.

### فقط خط فرمان

بدون نصب و بدون وابستگی (پایتون 3.8+):

```bash
python3 skills/german-data-validation/scripts/german_data_validation.py check ust-id DE123456789
python3 skills/german-data-validation/scripts/german_data_validation.py detect 86095742719
python3 skills/german-data-validation/scripts/german_data_validation.py audit kunden.csv
```

## محدودیت‌های صادقانه

- **خوش‌قالب بودن یعنی صادرشده بودن نیست.** ریاضی نمی‌تواند تأیید کند Steuer-ID واقعاً اختصاص یافته، USt-IdNr ثبت شده (VIES/BZSt) یا IBAN وجود دارد (بانک).
- **Steuernummer فقط تشخیص قالب است**؛ رقم کنترلی‌اش در هر ایالت فرق می‌کند و حدس زده نمی‌شود.
- **تخصیص PLZ** به دفترچهٔ Deutsche Post نیاز دارد؛ اینجا قالب و منطقه بررسی می‌شود.

## تست‌ها

۴۰ تست با بردارهای منتشرشده (مثال‌های رسمی IdNr، شماره تست ELSTER، IBAN مستندات، نمونهٔ منتشرشدهٔ شماره کارت شناسایی):

```bash
python3 -m pytest tests/ -q
```

## مجوز

MIT © 2026 Mohammad Abbasi
