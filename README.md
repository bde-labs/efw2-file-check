# efw2-file-check

Check the structure and totals of SSA EFW2 wage files offline.

[![Checks](https://github.com/bde-labs/efw2-file-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/efw2-file-check/actions/workflows/checks.yml) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Dependencies](https://img.shields.io/badge/dependencies-zero-brightgreen) ![License](https://img.shields.io/badge/license-MIT-green)

## Quickstart

From a source checkout, generate and check a synthetic file:

```sh
python3 -B -m efw2_file_check.samples valid > /tmp/example.efw2
uvx --from git+https://github.com/bde-labs/efw2-file-check efw2-file-check /tmp/example.efw2
pipx install git+https://github.com/bde-labs/efw2-file-check
python3 -B -m efw2_file_check /tmp/example.efw2
```

The output ends with:

```text
files: 1, errors: 0, warnings: 0
```

An offline checker for **made-up** SSA EFW2 (W-2) wage files in the tax year 2026 layout (SSA Publication 42-007, version 4, 11/12/2026). It lists structural mistakes before anyone uploads a file.

**This is an engineering demo on made-up data. It is not tax advice, and it is not a substitute for SSA's AccuWage or for SSA processing.** A clean run does not mean SSA will accept a file. Only the TY2026 layout is checked.

## Run it

From this folder:

    python3 -B -m efw2_file_check [--json] FILE...
    bash check

Standard library only, Python 3.9 or later, offline. The tool only reads files. Money is integer cents. Sample files are built by code (`python3 -B -m efw2_file_check.samples valid|compact|bad` writes one to stdout), because a 512-column fixed-width file with CR/LF cannot be copied reliably through an issue text.

## What it checks

1. **framing**: every record is exactly 512 bytes; the delimiter is CR/LF after every record or there is none at all (a lone LF or CR, a delimiter before the first record or inside a record is an error; the last record may omit its delimiter); upper case everywhere except the e-mail fields (RA 446-485, RE 279-318).
2. **sequence**: RA first and once; each RE block has RW records (each may be followed by its RO, then any RS records), then RT, then RU (required if there is an RO, not allowed otherwise), then RV (only with RS records); RF last and once with nothing after it; an unknown record identifier is an error; an RO or RU holding only blanks and zeros is a warning.
3. **totals and money**: money fields are digits only; RT counts the RW records of its block and adds up RW 188-264 for the seven money columns; RF counts all RW records.
4. **fields**: EIN rules and forbidden prefixes, SSN rules, tax year 2026, the Employer Signature PIN with its Luhn check digit, and the relational edits SSA rejects on (skipped for employment code Q or X), plus warnings above the 2026 caps ($184,500 wages, $11,439.00 tax).

Output is one line per finding, `<file>:<record#> <type> <check> <severity>: <message>`, then per file the employer and RW counts and each employer's totals, then a summary. Exit 1 if any finding is an error, 0 otherwise, 2 for an unreadable, empty or non-ASCII file or a usage error.

## Limits

RS and RV state content, RO and RU content beyond their presence, W-2c (EFW2C), RU-versus-RO totals, Puerto Rico and territory rules, name and SSN verification and generating files are out of scope. The RT and RF positions follow the Goal's reading of the publication. The spec's tables were not all re-read for this demo.


## Contributing

Report bugs or propose changes in [issues](https://github.com/bde-labs/efw2-file-check/issues). Discuss ideas in [Discussions](https://github.com/bde-labs/efw2-file-check/discussions).
