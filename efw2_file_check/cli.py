import json
import sys
from typing import Callable, List, NamedTuple, Optional, TextIO

from .frame import split_records
from .model import MAX_FILE_BYTES, RW_MONEY, Finding, InputError, Row, dollars
from .rules import Employer, check_layout
from .seq import build_layout

USAGE = "expected [--json] FILE..."
Reader = Callable[[str], bytes]
NL = chr(10)


class Options(NamedTuple):
    as_json: bool
    files: List[str]


class Report(NamedTuple):
    path: str
    findings: List[Finding]
    employers: List[Employer]


def read_file(path: str) -> bytes:
    try:
        with open(path, "rb") as handle:
            return handle.read(MAX_FILE_BYTES + 1)
    except OSError:
        raise InputError("cannot read the file")


def parse_args(argv: List[str]) -> Options:
    as_json = False
    files: List[str] = []
    for arg in argv:
        if arg == "--json" and not as_json:
            as_json = True
        elif arg.startswith("--"):
            raise InputError(USAGE)
        else:
            files.append(arg)
    if not files:
        raise InputError(USAGE)
    return Options(as_json, files)


def decode(raw: bytes) -> str:
    if len(raw) > MAX_FILE_BYTES:
        raise InputError("the file is over %d bytes" % MAX_FILE_BYTES)
    if len(raw) == 0:
        raise InputError("the file is empty")
    try:
        return raw.decode("ascii")
    except UnicodeDecodeError:
        raise InputError("the file is not ASCII")


def analyse(path: str, text: str) -> Report:
    recs, rows = split_records(text)
    lay = build_layout(recs)
    rows = rows + lay.rows
    employers = check_layout(lay, rows)
    ordered: List[Row] = sorted(rows, key=lambda row: row[0])
    return Report(path, [Finding(path, *row) for row in ordered], employers)


def employer_line(path: str, number: int, emp: Employer) -> str:
    names = [name for _, _, name in RW_MONEY]
    parts = ["%s %s" % (name, "?" if total is None else dollars(total)) for name, total in zip(names, emp.sums)]
    return "%s: employer %d EIN %s: RW %d, %s" % (path, number, emp.ein, emp.rw_count, ", ".join(parts))


def main(argv: List[str], out: Optional[TextIO] = None, err: Optional[TextIO] = None, reader: Reader = read_file) -> int:
    out = out if out is not None else sys.stdout
    err = err if err is not None else sys.stderr
    current = ""
    reports: List[Report] = []
    try:
        options = parse_args(argv)
        for path in options.files:
            current = path
            reports.append(analyse(path, decode(reader(path))))
    except InputError as problem:
        err.write("error: %s%s%s" % (current + ": " if current else "", problem, NL))
        return 2
    found = [f for r in reports for f in r.findings]
    errors = sum(1 for f in found if f.severity == "error")
    warnings = sum(1 for f in found if f.severity == "warning")
    line = "files: %d, errors: %d, warnings: %d" % (len(reports), errors, warnings)
    if options.as_json:
        rows = [{"file": f.file, "record": f.number, "type": f.kind, "check": f.check, "severity": f.severity, "message": f.message} for f in found]
        files = [{"file": r.path, "employers": len(r.employers), "rw_records": sum(e.rw_count for e in r.employers),
                  "totals": [{"ein": e.ein, "rw_records": e.rw_count, "cents": e.sums} for e in r.employers]} for r in reports]
        out.write(json.dumps({"summary": line, "findings": rows, "files": files}, indent=2) + NL)
    else:
        for r in reports:
            out.write("".join("%s:%d %s %s %s: %s" % (f.file, f.number, f.kind, f.check, f.severity, f.message) + NL for f in r.findings))
            out.write("%s: employers: %d, RW records: %d" % (r.path, len(r.employers), sum(e.rw_count for e in r.employers)) + NL)
            out.write("".join(employer_line(r.path, i, e) + NL for i, e in enumerate(r.employers, 1)))
        out.write(line + NL)
    return 1 if errors else 0


def main_cli() -> int:
    """Run the command line entry point."""
    import sys
    return main(sys.argv[1:])
