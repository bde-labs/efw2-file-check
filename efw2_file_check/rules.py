from typing import List, NamedTuple, Optional

from .model import EIN_BAD, RT_MONEY, RW_MONEY, SS_TAX_CAP, SS_WAGE_CAP, Block, Rec, Rows, dollars, field, money
from .seq import Layout


class Employer(NamedTuple):
    ein: str
    rw_count: int
    sums: List[Optional[int]]


def ein_problem(value: str, employer: bool) -> Optional[str]:
    if len(value) != 9 or not value.isascii() or not value.isdigit():
        return "must be 9 digits, found %r" % value
    prefix = value[:2]
    if prefix in EIN_BAD or (employer and prefix == "00"):
        return "prefix %s is not allowed" % prefix
    return None


def luhn_digit(digits: str) -> int:
    total = 0
    for index, char in enumerate(reversed(digits)):
        value = int(char) * (2 if index % 2 == 0 else 1)
        total += value - 9 if value > 9 else value
    return (10 - total % 10) % 10


def pin_problem(value: str) -> Optional[str]:
    if value == " " * 10:
        return None
    body = value[2:8]
    if len(value) != 10 or value[0] != "S" or value[1] != "-" or value[8] != "-" or not (body + value[9]).isascii() or not (body + value[9]).isdigit():
        return "must be blank or S-dddddd-d, found %r" % value
    if luhn_digit(body) != int(value[9]):
        return "check digit %s is wrong, expected %d" % (value[9], luhn_digit(body))
    return None


def check_ra(rec: Rec, out: Rows) -> None:
    problem = ein_problem(field(rec, 3, 11), False)
    if problem:
        out.append((rec.number, "RA", "fields", "error", "submitter EIN (3-11) " + problem))


def check_re(rec: Rec, out: Rows) -> None:
    if not rec.whole:
        return
    if field(rec, 3, 6) != "2026":
        out.append((rec.number, "RE", "fields", "error", "tax year (3-6) is %r; this layout implements TY2026 only" % field(rec, 3, 6)))
    problem = ein_problem(field(rec, 8, 16), True)
    if problem:
        out.append((rec.number, "RE", "fields", "error", "employer EIN (8-16) " + problem))
    problem = pin_problem(field(rec, 319, 328))
    if problem:
        out.append((rec.number, "RE", "fields", "error", "Employer Signature PIN (319-328) " + problem))


def check_rw(rec: Rec, skip: bool, out: Rows) -> List[Optional[int]]:
    values: List[Optional[int]] = [None] * len(RW_MONEY)
    if not rec.whole:
        return values
    ssn = field(rec, 3, 11)
    if len(ssn) != 9 or not ssn.isascii() or not ssn.isdigit():
        out.append((rec.number, "RW", "fields", "error", "SSN (3-11) must be 9 digits, found %r" % ssn))
    elif ssn == "000000000":
        out.append((rec.number, "RW", "fields", "info", "SSN is all zeros (not available)"))
    elif ssn[:3] == "666" or ssn[0] == "9":
        out.append((rec.number, "RW", "fields", "error", "SSN (3-11) may not start with %s" % ("666" if ssn[:3] == "666" else "9")))
    for index, (start, end, name) in enumerate(RW_MONEY):
        values[index] = money(rec, start, end)
        if values[index] is None:
            out.append((rec.number, "RW", "money", "error", "%s (%d-%d) must be 11 digits, found %r" % (name, start, end, field(rec, start, end))))
    wages, tax, ss_wages, ss_tax, med_wages, med_tax, ss_tips = values
    if skip or None in (ss_wages, ss_tax, med_wages, med_tax, ss_tips):
        return values
    assert ss_wages is not None and ss_tax is not None and med_wages is not None and med_tax is not None and ss_tips is not None
    base = ss_wages + ss_tips
    if med_wages < base:
        out.append((rec.number, "RW", "relational", "error", "Medicare wages %s are below SS wages plus SS tips %s" % (dollars(med_wages), dollars(base))))
    if ss_tax > 0 and base == 0:
        out.append((rec.number, "RW", "relational", "error", "SS tax %s with zero SS wages and tips" % dollars(ss_tax)))
    if med_tax > 0 and med_wages == 0:
        out.append((rec.number, "RW", "relational", "error", "Medicare tax %s with zero Medicare wages" % dollars(med_tax)))
    if base > SS_WAGE_CAP:
        out.append((rec.number, "RW", "relational", "warning", "SS wages plus SS tips %s are above the 2026 cap %s" % (dollars(base), dollars(SS_WAGE_CAP))))
    if ss_tax > SS_TAX_CAP:
        out.append((rec.number, "RW", "relational", "warning", "SS tax %s is above the 2026 cap %s" % (dollars(ss_tax), dollars(SS_TAX_CAP))))
    return values


def check_block(block: Block, out: Rows) -> Employer:
    check_re(block.head, out)
    skip = block.head.whole and field(block.head, 219, 219) in ("Q", "X")
    sums: List[Optional[int]] = [0] * len(RW_MONEY)
    for rw in block.rws:
        values = check_rw(rw, skip, out)
        for index, value in enumerate(values):
            current = sums[index]
            sums[index] = None if value is None or current is None else current + value
    rt = block.rt
    if rt is not None and rt.whole:
        count = money(rt, 3, 9)
        if count is None:
            out.append((rt.number, "RT", "money", "error", "RW count (3-9) must be 7 digits, found %r" % field(rt, 3, 9)))
        elif count != len(block.rws):
            out.append((rt.number, "RT", "totals", "error", "RW count (3-9): expected %d, found %d" % (len(block.rws), count)))
        for index, (start, end) in enumerate(RT_MONEY):
            name = RW_MONEY[index][2]
            stated = money(rt, start, end)
            if stated is None:
                out.append((rt.number, "RT", "money", "error", "%s total (%d-%d) must be 15 digits, found %r" % (name, start, end, field(rt, start, end))))
            elif sums[index] is not None and stated != sums[index]:
                out.append((rt.number, "RT", "totals", "error", "%s total (%d-%d): expected %s, found %s" % (name, start, end, dollars(sums[index] or 0), dollars(stated))))
    return Employer(field(block.head, 8, 16), len(block.rws), sums)


def check_layout(lay: Layout, out: Rows) -> List[Employer]:
    if lay.ra is not None:
        check_ra(lay.ra, out)
    employers = [check_block(block, out) for block in lay.blocks]
    rf = lay.rf
    if rf is not None and rf.whole:
        total = sum(len(block.rws) for block in lay.blocks)
        count = money(rf, 8, 16)
        if count is None:
            out.append((rf.number, "RF", "money", "error", "RW count (8-16) must be 9 digits, found %r" % field(rf, 8, 16)))
        elif count != total:
            out.append((rf.number, "RF", "totals", "error", "RW count (8-16): expected %d, found %d" % (total, count)))
    return employers
