# Using german-data-validation outside Claude

The skill is one `SKILL.md` plus one zero-dependency Python script,
so every agent that can read a rules file and run a command can use
it.

## Cursor

Copy `german-data-validation.mdc` into your project's
`.muse/rules/` folder (or add it via Cursor Settings → Rules).
Keep the `skills/german-data-validation/` folder in the repo so the
rule can call the validator script. The rule is `alwaysApply: false`
— Cursor pulls it in when German identifiers are in play; mention
"german-data-validation" to force it.

## Windsurf

Copy the contents of `german-data-validation.mdc` (without the YAML
frontmatter) into `.windsurf/rules/german-data-validation.md`, or
paste it into your global rules. Keep the script in the repo and
point Windsurf at
`skills/german-data-validation/scripts/german_data_validation.py`.

## Cline

Put the rule text into `.muserules/german-data-validation.md` in
your project. Cline reads every file in `.muserules/`; the script
path in the rule works as-is if the `skills/` folder is present.

## Continue

Add the rule as a context/rules file: save it as
`.continue/rules/german-data-validation.md` (Continue picks up
markdown rules from that folder), or reference
`skills/german-data-validation/SKILL.md` from your Continue config
as a docs/context provider.

## Any other agent

The contract is just the CLI:

```bash
python3 skills/german-data-validation/scripts/german_data_validation.py check <type> <value> [--json]
python3 skills/german-data-validation/scripts/german_data_validation.py detect <value>
python3 skills/german-data-validation/scripts/german_data_validation.py audit <file.csv> [--map col=type]
```

Exit code `0` = valid, `1` = invalid values found, `2` = usage
error. `--json` gives structured results (`valid`, `errors`,
`warnings`, `normalized`, `details`) for tool-calling agents.
