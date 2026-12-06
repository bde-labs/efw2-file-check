from typing import List, Tuple

from .model import RECORD_LEN, Rec, Rows

LOWER_OK = {"RA": (446, 485), "RE": (279, 318)}


def split_records(text: str) -> Tuple[List[Rec], Rows]:
    rows: Rows = []
    recs: List[Rec] = []
    if chr(13) not in text and chr(10) not in text:
        chunks = [text[i:i + RECORD_LEN] for i in range(0, len(text), RECORD_LEN)]
        if len(text) % RECORD_LEN:
            rows.append((0, "--", "framing", "error", "file length %d is not a multiple of %d (no delimiters used); the last record has %d bytes" % (len(text), RECORD_LEN, len(chunks[-1]))))
    else:
        chunks = []
        start = 0
        i = 0
        while i < len(text):
            char = text[i]
            if char == chr(13) and text[i + 1:i + 2] == chr(10):
                chunks.append(text[start:i])
                i += 2
                start = i
            elif char in (chr(13), chr(10)):
                label = "CR" if char == chr(13) else "LF"
                rows.append((len(chunks) + 1, text[start:start + 2] or "--", "framing", "error", "a lone %s is used as the delimiter after byte %d; CR/LF is required" % (label, i - start)))
                chunks.append(text[start:i])
                i += 1
                start = i
            else:
                i += 1
        if start < len(text):
            chunks.append(text[start:])
    for chunk in chunks:
        if chunk == "":
            rows.append((len(recs) + 1, "--", "framing", "error", "an empty line where record %d should be (a delimiter before the first record or two in a row)" % (len(recs) + 1)))
            continue
        rec = Rec(len(recs) + 1, chunk, len(chunk) == RECORD_LEN)
        recs.append(rec)
        if not rec.whole:
            rows.append((rec.number, rec.ident, "framing", "error", "record has %d bytes, expected %d" % (len(chunk), RECORD_LEN)))
            continue
        low, high = LOWER_OK.get(rec.ident, (0, 0))
        for index, char in enumerate(chunk):
            if char.islower() and not low <= index + 1 <= high:
                rows.append((rec.number, rec.ident, "framing", "error", "lower-case letter at position %d; upper case is required here" % (index + 1)))
                break
    return recs, rows
