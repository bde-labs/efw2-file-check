from typing import List, Optional, Sequence

from .model import RECORD_LEN, RT_MONEY, RW_MONEY

CRLF = chr(13) + chr(10)


def put(rec: str, start: int, end: int, value: str) -> str:
    width = end - start + 1
    assert len(value) <= width
    return rec[:start - 1] + value.ljust(width) + rec[end:]


def num(start: int, end: int, value: int) -> str:
    return str(value).rjust(end - start + 1, "0")


def blank(ident: str) -> str:
    return put(" " * RECORD_LEN, 1, 2, ident)


def ra(ein: str = "990000009") -> str:
    rec = put(blank("RA"), 3, 11, ein)
    rec = put(rec, 38, 94, "TEST SUBMITTER")
    rec = put(rec, 117, 138, "1 TEST STREET")
    rec = put(rec, 139, 160, "TESTVILLE")
    rec = put(rec, 161, 162, "ZZ")
    rec = put(rec, 396, 422, "TEST CONTACT")
    rec = put(rec, 446, 485, "test" + chr(64) + "example.invalid")
    return rec


def re_rec(ein: str = "990000001", year: str = "2026", code: str = "A", pin: str = "") -> str:
    rec = put(blank("RE"), 3, 6, year)
    rec = put(rec, 8, 16, ein)
    rec = put(rec, 40, 96, "TEST EMPLOYER ONE")
    rec = put(rec, 119, 140, "2 TEST AVENUE")
    rec = put(rec, 141, 162, "TESTVILLE")
    rec = put(rec, 163, 164, "ZZ")
    rec = put(rec, 174, 174, "R")
    rec = put(rec, 219, 219, code)
    rec = put(rec, 220, 220, " ")
    rec = put(rec, 222, 248, "TEST CONTACT")
    rec = put(rec, 279, 318, "payroll" + chr(64) + "example.invalid")
    return put(rec, 319, 328, pin)


def rw(ssn: str = "000123456", wages: int = 5000000, fed: int = 400000, ss_wages: int = 5000000, ss_tax: int = 310000,
       med_wages: int = 5000000, med_tax: int = 72500, ss_tips: int = 0) -> str:
    rec = put(blank("RW"), 3, 11, ssn)
    rec = put(rec, 12, 26, "TEST")
    rec = put(rec, 42, 61, "EMPLOYEE")
    values = (wages, fed, ss_wages, ss_tax, med_wages, med_tax, ss_tips)
    for (start, end, _), value in zip(RW_MONEY, values):
        rec = put(rec, start, end, num(start, end, value))
    return rec


def ro() -> str:
    return put(blank("RO"), 3, 13, num(3, 13, 1200))


def rt(rws: Sequence[str]) -> str:
    rec = put(blank("RT"), 3, 9, num(3, 9, len(rws)))
    for (a, b, _), (start, end) in zip(RW_MONEY, RT_MONEY):
        rec = put(rec, start, end, num(start, end, sum(int(r[a - 1:b]) for r in rws)))
    return rec


def ru() -> str:
    return put(blank("RU"), 3, 17, num(3, 17, 1200))


def rf(count: int) -> str:
    return put(blank("RF"), 8, 16, num(8, 16, count))


def join(records: Sequence[str], delimited: bool = True) -> bytes:
    text = (CRLF if delimited else "").join(records) + (CRLF if delimited else "")
    return text.encode("ascii")


def valid_records() -> List[str]:
    first = [rw(ssn="000123456"), rw(ssn="000123457", wages=1234500, ss_wages=1234500, med_wages=1234500, ss_tax=76539, med_tax=17900),
             rw(ssn="000123458", wages=5960, ss_wages=5960, med_wages=5960, fed=0, ss_tax=370, med_tax=86)]
    second = [rw(ssn="000223456"), rw(ssn="000223457", wages=100000, ss_wages=100000, med_wages=100000, fed=0, ss_tax=6200, med_tax=1450)]
    return ([ra(), re_rec("990000001", pin="S-123456-6")] + first + [rt(first), re_rec("990000002")]
            + [second[0], second[1], ro(), rt(second), ru(), rf(5)])


def sample_bytes(name: str) -> bytes:
    recs = valid_records()
    if name == "valid":
        return join(recs)
    if name == "compact":
        return join(recs, False)
    if name == "bad":
        recs[-1] = rf(4)
        recs[5] = put(recs[5], 10, 24, num(10, 24, int(recs[5][9:24]) + 1))
        return join(recs)
    raise KeyError(name)


if __name__ == "__main__":
    import sys

    sys.stdout.buffer.write(sample_bytes(sys.argv[1]))
