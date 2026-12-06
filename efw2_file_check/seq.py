from typing import List, Optional, Tuple

from .model import KNOWN, Block, Rec, Rows


class Layout:
    def __init__(self) -> None:
        self.ra: Optional[Rec] = None
        self.blocks: List[Block] = []
        self.rf: Optional[Rec] = None
        self.rows: Rows = []


def close(block: Block, out: Rows) -> None:
    rt = block.rt
    if rt is None:
        out.append((block.head.number, "RE", "sequence", "error", "RT missing for the employer that starts at record %d" % block.head.number))
        return
    if not block.rws:
        out.append((rt.number, "RT", "sequence", "error", "the employer block has no RW record"))
    if block.ros and block.ru is None:
        out.append((rt.number, "RT", "sequence", "error", "RU missing: the employer block has RO records"))
    if not block.ros and block.ru is not None:
        out.append((block.ru.number, "RU", "sequence", "error", "RU is not allowed: the employer block has no RO records"))
    if block.rv is not None and not block.rss:
        out.append((block.rv.number, "RV", "sequence", "error", "RV is not allowed: the employer block has no RS records"))


def blank_or_zero(rec: Rec, out: Rows) -> None:
    if rec.whole and all(c in " 0" for c in rec.text[2:]):
        out.append((rec.number, rec.ident, "sequence", "warning", "positions 3-512 hold only blanks and zeros; omit the record"))


def build_layout(recs: List[Rec]) -> Layout:
    lay = Layout()
    out = lay.rows
    state = "start"
    block: Optional[Block] = None
    prev = ""
    for rec in recs:
        ident = rec.ident
        if state == "done":
            out.append((rec.number, ident, "sequence", "error", "second RF record" if ident == "RF" else "data after the RF record"))
            continue
        if ident not in KNOWN:
            out.append((rec.number, ident, "sequence", "error", "unknown record identifier %r" % ident))
            continue
        if state == "start":
            if ident != "RA":
                out.append((rec.number, ident, "sequence", "error", "the first record must be RA, found %s" % ident))
            state = "ra"
            if ident == "RA":
                lay.ra = rec
                continue
        if ident == "RA":
            out.append((rec.number, ident, "sequence", "error", "RA may appear only once, as the first record"))
            continue
        if ident in ("RE", "RF") and block is not None:
            close(block, out)
            block = None
        if ident == "RE":
            block = Block(rec)
            lay.blocks.append(block)
            state, prev = "block", "RE"
        elif ident == "RF":
            lay.rf = rec
            state = "done"
            if not lay.blocks:
                out.append((rec.number, ident, "sequence", "error", "RF found with no employer block (RE) before it"))
        elif state == "block" and block is not None and ident == "RW":
            block.rws.append(rec)
            prev = "RW"
        elif state == "block" and block is not None and ident == "RO":
            if prev != "RW":
                out.append((rec.number, ident, "sequence", "error", "RO must immediately follow its RW record, found after %s" % prev))
            block.ros.append(rec)
            blank_or_zero(rec, out)
            prev = "RO"
        elif state == "block" and block is not None and ident == "RS" and prev in ("RW", "RO", "RS"):
            block.rss.append(rec)
            prev = "RS"
        elif state == "block" and block is not None and ident == "RT":
            block.rt = rec
            state, prev = "tail", "RT"
        elif state == "tail" and ident == "RU" and prev == "RT" and lay.blocks:
            lay.blocks[-1].ru = rec
            blank_or_zero(rec, out)
            prev = "RU"
        elif state == "tail" and ident == "RV" and prev in ("RT", "RU") and lay.blocks:
            lay.blocks[-1].rv = rec
            prev = "RV"
        else:
            out.append((rec.number, ident, "sequence", "error", "%s is not allowed here, after %s" % (ident, prev or "RA")))
    if block is not None:
        close(block, out)
    if lay.rf is None:
        out.append((recs[-1].number if recs else 0, "--", "sequence", "error", "RF (final) record missing"))
    return lay
