import io
import json
import unittest
from typing import Callable, Dict, List, Optional, Tuple

from efw2_file_check import samples as s
from efw2_file_check.cli import main

NL = chr(10)
CRLF = chr(13) + chr(10)


def run(data: bytes, *flags: str) -> Tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    code = main(list(flags) + ["t.efw2"], out, err, lambda path: data)
    return code, out.getvalue(), err.getvalue()


def lines(out: str, check: str, severity: str) -> List[str]:
    return [row for row in out.split(NL) if row.startswith("t.efw2:") and (" %s %s: " % (check, severity)) in row]


def valid() -> List[str]:
    return s.valid_records()


def edit(recs: List[str], index: int, start: int, end: int, value: str) -> List[str]:
    copy = list(recs)
    copy[index] = s.put(copy[index], start, end, value)
    return copy


def one_employer(rws: List[str], code: str = "A", pin: str = "", ein: str = "990000001", ra_ein: str = "990000009") -> List[str]:
    return [s.ra(ra_ein), s.re_rec(ein, code=code, pin=pin)] + rws + [s.rt(rws), s.rf(len(rws))]


def status(recs: List[str]) -> Tuple[int, str]:
    code, out, _ = run(s.join(recs))
    return code, out


class Efw2Tests(unittest.TestCase):
    def test_valid_file_with_crlf_exits_zero(self) -> None:
        code, out, err = run(s.join(valid()))
        self.assertEqual((code, err), (0, ""))
        self.assertIn("t.efw2: employers: 2, RW records: 5" + NL, out)
        self.assertTrue(out.endswith("files: 1, errors: 0, warnings: 0" + NL))

    def test_valid_file_without_delimiters_exits_zero(self) -> None:
        code, out, _ = run(s.join(valid(), False))
        self.assertEqual(code, 0)
        self.assertTrue(out.endswith("files: 1, errors: 0, warnings: 0" + NL))

    def test_valid_file_without_a_final_delimiter_exits_zero(self) -> None:
        self.assertEqual(run(s.join(valid())[:-2])[0], 0)

    def test_money_with_leading_zeros_is_read_as_cents(self) -> None:
        rec = s.rw(wages=5960, ss_wages=5960, med_wages=5960, fed=0, ss_tax=370, med_tax=86)
        self.assertEqual(rec[187:198], "00000005960")
        code, out, _ = run(s.join(one_employer([rec])))
        self.assertEqual(code, 0)
        self.assertIn("RW 1, wages 59.60, federal tax 0.00, SS wages 59.60, SS tax 3.70, Medicare wages 59.60, Medicare tax 0.86, SS tips 0.00", out)

    def test_511_byte_record_is_an_error(self) -> None:
        recs = valid()
        recs[2] = recs[2][:511]
        code, out, _ = run(s.join(recs))
        self.assertEqual(code, 1)
        self.assertEqual(lines(out, "framing", "error"), ["t.efw2:3 RW framing error: record has 511 bytes, expected 512"])

    def test_lf_only_file_is_an_error(self) -> None:
        code, out, _ = run(s.join(valid()).replace(CRLF.encode("ascii"), NL.encode("ascii")))
        self.assertEqual(code, 1)
        self.assertEqual(len(lines(out, "framing", "error")), 13)
        self.assertIn("t.efw2:1 RA framing error: a lone LF is used as the delimiter after byte 512; CR/LF is required", out)

    def test_cr_only_and_mixed_delimiters_are_errors(self) -> None:
        data = s.join(valid()).replace(CRLF.encode("ascii"), chr(13).encode("ascii"), 1)
        code, out, _ = run(data)
        self.assertEqual(code, 1)
        self.assertEqual(lines(out, "framing", "error"), ["t.efw2:1 RA framing error: a lone CR is used as the delimiter after byte 512; CR/LF is required"])

    def test_delimiter_before_the_first_record_is_an_error(self) -> None:
        code, out, _ = run(CRLF.encode("ascii") + s.join(valid()))
        self.assertEqual(code, 1)
        self.assertEqual(len(lines(out, "framing", "error")), 1)
        self.assertIn("an empty line where record 1 should be", out)

    def test_delimiter_inside_a_record_is_an_error(self) -> None:
        recs = valid()
        recs[4] = recs[4][:300] + CRLF + recs[4][300:]
        code, out, _ = run(s.join(recs))
        self.assertEqual(code, 1)
        self.assertEqual(len(lines(out, "framing", "error")), 2)

    def test_file_without_delimiters_must_be_a_multiple_of_512(self) -> None:
        code, out, _ = run(s.join(valid(), False) + b"X")
        self.assertEqual(code, 1)
        self.assertIn("t.efw2:0 -- framing error: file length 6657 is not a multiple of 512 (no delimiters used); the last record has 1 bytes", out)

    def test_lower_case_is_allowed_only_in_the_email_fields(self) -> None:
        recs = edit(valid(), 2, 12, 15, "john")
        code, out, _ = run(s.join(recs))
        self.assertEqual(code, 1)
        self.assertEqual(lines(out, "framing", "error"), ["t.efw2:3 RW framing error: lower-case letter at position 12; upper case is required here"])

    def test_rf_missing_is_an_error(self) -> None:
        code, out, _ = run(s.join(valid()[:-1]))
        self.assertEqual(code, 1)
        self.assertEqual(lines(out, "sequence", "error"), ["t.efw2:12 -- sequence error: RF (final) record missing"])

    def test_second_rf_is_an_error(self) -> None:
        code, out, _ = run(s.join(valid() + [s.rf(5)]))
        self.assertEqual(code, 1)
        self.assertEqual(lines(out, "sequence", "error"), ["t.efw2:14 RF sequence error: second RF record"])

    def test_data_after_rf_is_an_error(self) -> None:
        code, out, _ = run(s.join(valid() + [s.rw()]))
        self.assertEqual(code, 1)
        self.assertEqual(lines(out, "sequence", "error"), ["t.efw2:14 RW sequence error: data after the RF record"])

    def test_missing_rt_is_an_error(self) -> None:
        recs = valid()
        del recs[5]
        code, out, _ = run(s.join(recs))
        self.assertEqual(code, 1)
        self.assertEqual(lines(out, "sequence", "error"), ["t.efw2:2 RE sequence error: RT missing for the employer that starts at record 2"])

    def test_ro_without_ru_is_an_error(self) -> None:
        recs = valid()
        del recs[11]
        code, out, _ = run(s.join(recs))
        self.assertEqual(code, 1)
        self.assertIn("t.efw2:11 RT sequence error: RU missing: the employer block has RO records", out)

    def test_ru_without_ro_is_an_error(self) -> None:
        recs = valid()
        recs.insert(6, s.ru())
        code, out, _ = run(s.join(recs))
        self.assertEqual(code, 1)
        self.assertIn("t.efw2:7 RU sequence error: RU is not allowed: the employer block has no RO records", out)

    def test_unknown_record_identifier_is_an_error(self) -> None:
        recs = valid()
        recs.insert(3, s.blank("RX"))
        code, out, _ = run(s.join(recs))
        self.assertEqual(code, 1)
        self.assertEqual(lines(out, "sequence", "error"), ["t.efw2:4 RX sequence error: unknown record identifier 'RX'"])

    def test_ra_must_be_first_and_only_once(self) -> None:
        recs = valid()
        recs.insert(3, s.ra())
        self.assertEqual(lines(run(s.join(recs))[1], "sequence", "error"), ["t.efw2:4 RA sequence error: RA may appear only once, as the first record"])
        out = run(s.join(valid()[1:]))[1]
        self.assertIn("t.efw2:1 RE sequence error: the first record must be RA, found RE", out)

    def test_rs_and_rv_records_are_accepted(self) -> None:
        recs = valid()
        recs.insert(10, s.put(s.blank("RS"), 3, 12, "TEST STATE"))
        recs.insert(13, s.put(s.blank("RV"), 3, 12, "TEST TOTAL"))
        code, out, _ = run(s.join(recs))
        self.assertEqual((code, lines(out, "sequence", "error")), (0, []))

    def test_ro_must_immediately_follow_its_rw(self) -> None:
        recs = valid()
        recs.insert(7, recs.pop(9))
        code, out, _ = run(s.join(recs))
        self.assertEqual(code, 1)
        self.assertEqual(lines(out, "sequence", "error"), ["t.efw2:8 RO sequence error: RO must immediately follow its RW record, found after RE"])

    def test_rv_without_rs_is_an_error(self) -> None:
        recs = valid()
        recs.insert(6, s.put(s.blank("RV"), 3, 12, "TEST TOTAL"))
        code, out, _ = run(s.join(recs))
        self.assertEqual(code, 1)
        self.assertIn("RV sequence error: RV is not allowed: the employer block has no RS records", out)

    def test_ro_and_ru_with_only_blanks_and_zeros_are_warnings(self) -> None:
        recs = valid()
        recs[9] = s.blank("RO")
        recs[11] = s.put(s.blank("RU"), 3, 17, "0" * 15)
        code, out, _ = run(s.join(recs))
        self.assertEqual(code, 0)
        self.assertEqual(len(lines(out, "sequence", "warning")), 2)
        self.assertTrue(out.endswith("files: 1, errors: 0, warnings: 2" + NL))

    def test_rt_count_off_by_one_is_an_error(self) -> None:
        code, out, _ = run(s.join(edit(valid(), 5, 3, 9, "0000004")))
        self.assertEqual(code, 1)
        self.assertEqual(lines(out, "totals", "error"), ["t.efw2:6 RT totals error: RW count (3-9): expected 3, found 4"])

    def test_rt_wages_off_by_one_cent_is_an_error(self) -> None:
        recs = valid()
        recs = edit(recs, 5, 10, 24, str(int(recs[5][9:24]) + 1).rjust(15, "0"))
        code, out, _ = run(s.join(recs))
        self.assertEqual(code, 1)
        self.assertEqual(lines(out, "totals", "error"), ["t.efw2:6 RT totals error: wages total (10-24): expected 62404.60, found 62404.61"])

    def test_each_rt_money_total_is_compared(self) -> None:
        for index, (start, end) in enumerate(s.RT_MONEY):
            recs = edit(valid(), 5, start, end, "0" * 15)
            code, out, _ = run(s.join(recs))
            self.assertEqual(code, 1 if index != 6 else 0)
            self.assertEqual(len(lines(out, "totals", "error")), 1 if index != 6 else 0, out)

    def test_rf_count_of_four_is_an_error(self) -> None:
        code, out, _ = run(s.join(edit(valid(), 12, 8, 16, "000000004")))
        self.assertEqual(code, 1)
        self.assertEqual(lines(out, "totals", "error"), ["t.efw2:13 RF totals error: RW count (8-16): expected 5, found 4"])

    def test_money_field_with_a_space_is_an_error(self) -> None:
        code, out, _ = run(s.join(edit(valid(), 2, 188, 198, "0000 000100")))
        self.assertEqual(code, 1)
        self.assertEqual(lines(out, "money", "error"), ["t.efw2:3 RW money error: wages (188-198) must be 11 digits, found '0000 000100'"])
        self.assertIn("wages ?", out)
        self.assertEqual(lines(out, "totals", "error"), [])

    def test_employer_ein_all_zeros_is_an_error_but_not_for_the_submitter(self) -> None:
        rws = [s.rw()]
        code, out = status(one_employer(rws, ein="000000000"))
        self.assertEqual(code, 1)
        self.assertEqual(lines(out, "fields", "error"), ["t.efw2:2 RE fields error: employer EIN (8-16) prefix 00 is not allowed"])
        self.assertEqual(status(one_employer(rws, ra_ein="000000000"))[0], 0)

    def test_forbidden_ein_prefixes(self) -> None:
        rws = [s.rw()]
        for prefix in ("07", "89"):
            code, out = status(one_employer(rws, ein=prefix + "0000001", ra_ein=prefix + "0000009"))
            self.assertEqual(code, 1)
            self.assertEqual(len(lines(out, "fields", "error")), 2)
        self.assertEqual(status(one_employer(rws, ein="990000001"))[0], 0)
        self.assertEqual(lines(status(one_employer(rws, ein="99000000A"))[1], "fields", "error"), ["t.efw2:2 RE fields error: employer EIN (8-16) must be 9 digits, found '99000000A'"])

    def test_ssn_rules(self) -> None:
        for ssn in ("666123456", "900123456"):
            code, out = status(one_employer([s.rw(ssn=ssn)]))
            self.assertEqual(code, 1)
            self.assertEqual(len(lines(out, "fields", "error")), 1)
        self.assertEqual(status(one_employer([s.rw(ssn="000123456")]))[0], 0)
        code, out = status(one_employer([s.rw(ssn="000000000")]))
        self.assertEqual(code, 0)
        self.assertEqual(lines(out, "fields", "info"), ["t.efw2:3 RW fields info: SSN is all zeros (not available)"])

    def test_tax_year_must_be_2026(self) -> None:
        recs = one_employer([s.rw()])
        recs[1] = s.re_rec(year="2025")
        code, out = status(recs)
        self.assertEqual(code, 1)
        self.assertEqual(lines(out, "fields", "error"), ["t.efw2:2 RE fields error: tax year (3-6) is '2025'; this layout implements TY2026 only"])

    def test_signature_pin_rules(self) -> None:
        self.assertEqual(status(one_employer([s.rw()], pin="S-123456-6"))[0], 0)
        self.assertEqual(status(one_employer([s.rw()], pin=""))[0], 0)
        code, out = status(one_employer([s.rw()], pin="S-123456-4"))
        self.assertEqual(code, 1)
        self.assertEqual(lines(out, "fields", "error"), ["t.efw2:2 RE fields error: Employer Signature PIN (319-328) check digit 4 is wrong, expected 6"])
        for pin in ("s-123456-6", "S 123456 6", "S-12345X-6", "S-123456-Y"):
            code, out = status(one_employer([s.rw()], pin=pin))
            self.assertEqual(code, 1, pin)
            self.assertEqual(len(lines(out, "fields", "error")), 1, pin)

    def test_medicare_wages_below_social_security_wages_plus_tips_is_an_error(self) -> None:
        rw = s.rw(ss_wages=5000000, ss_tips=0, med_wages=4999900)
        code, out = status(one_employer([rw]))
        self.assertEqual(code, 1)
        self.assertEqual(lines(out, "relational", "error"), ["t.efw2:3 RW relational error: Medicare wages 49999.00 are below SS wages plus SS tips 50000.00"])
        self.assertEqual(status(one_employer([s.rw(ss_wages=4000000, ss_tips=1000000, med_wages=5000000)]))[0], 0)
        self.assertEqual(status(one_employer([s.rw(ss_wages=4000000, ss_tips=1000000, med_wages=4999999)]))[0], 1)

    def test_tax_without_wages_is_an_error(self) -> None:
        code, out = status(one_employer([s.rw(ss_wages=0, ss_tips=0, ss_tax=100, med_wages=5000000)]))
        self.assertEqual(lines(out, "relational", "error"), ["t.efw2:3 RW relational error: SS tax 1.00 with zero SS wages and tips"])
        code, out = status(one_employer([s.rw(ss_wages=0, med_wages=0, med_tax=100, ss_tax=0)]))
        self.assertEqual(lines(out, "relational", "error"), ["t.efw2:3 RW relational error: Medicare tax 1.00 with zero Medicare wages"])

    def test_social_security_caps_are_warnings(self) -> None:
        over = s.rw(wages=18450001, ss_wages=18450001, med_wages=18450001, ss_tax=1143901, fed=0, med_tax=0)
        code, out = status(one_employer([over]))
        self.assertEqual(code, 0)
        self.assertEqual(len(lines(out, "relational", "warning")), 2)
        at_cap = s.rw(wages=18450000, ss_wages=18450000, med_wages=18450000, ss_tax=1143900, fed=0, med_tax=0)
        self.assertEqual(lines(status(one_employer([at_cap]))[1], "relational", "warning"), [])

    def test_employment_codes_q_and_x_skip_the_relational_edits(self) -> None:
        rw = s.rw(ss_wages=5000000, med_wages=0, ss_tax=100, med_tax=100)
        self.assertEqual(status(one_employer([rw]))[0], 1)
        for code in ("X", "Q"):
            self.assertEqual(status(one_employer([rw], code=code))[0], 0)

    def test_json_output_has_summary_findings_and_files(self) -> None:
        code, out, _ = run(s.join(s.valid_records()[:-1]), "--json")
        found = json.loads(out)
        self.assertEqual(code, 1)
        self.assertEqual(found["summary"], "files: 1, errors: 1, warnings: 0")
        self.assertEqual(found["findings"][0]["check"], "sequence")
        self.assertEqual(found["files"][0]["employers"], 2)

    def test_two_files_are_reported_in_order(self) -> None:
        out, err = io.StringIO(), io.StringIO()
        files: Dict[str, bytes] = {"a.efw2": s.sample_bytes("valid"), "b.efw2": s.sample_bytes("bad")}
        code = main(["a.efw2", "b.efw2"], out, err, lambda path: files[path])
        text = out.getvalue()
        self.assertEqual(code, 1)
        self.assertLess(text.index("a.efw2: employers"), text.index("b.efw2:6 RT"))
        self.assertTrue(text.endswith("files: 2, errors: 2, warnings: 0" + NL))

    def test_empty_non_ascii_oversized_and_unreadable_files_exit_two(self) -> None:
        self.assertEqual(run(b""), (2, "", "error: t.efw2: the file is empty" + NL))
        self.assertEqual(run(b"RA" + bytes([200]))[2], "error: t.efw2: the file is not ASCII" + NL)
        self.assertEqual(run(b" " * 5000001)[2], "error: t.efw2: the file is over 5000000 bytes" + NL)
        out, err = io.StringIO(), io.StringIO()
        self.assertEqual(main(["/nonexistent/none.efw2"], out, err), 2)
        self.assertEqual(err.getvalue(), "error: /nonexistent/none.efw2: cannot read the file" + NL)

    def test_usage_errors_exit_two(self) -> None:
        out, err = io.StringIO(), io.StringIO()
        self.assertEqual(main(["--nope", "x"], out, err), 2)
        self.assertEqual(err.getvalue(), "error: expected [--json] FILE..." + NL)
        self.assertEqual(main([], io.StringIO(), io.StringIO()), 2)
        self.assertEqual(main(["--json", "--json", "x"], io.StringIO(), io.StringIO()), 2)


if __name__ == "__main__":
    unittest.main()
