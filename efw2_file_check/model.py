from typing import List, NamedTuple, Optional, Tuple

RECORD_LEN = 512
MAX_FILE_BYTES = 5000000
KNOWN = ("RA", "RE", "RW", "RO", "RS", "RT", "RU", "RV", "RF")
# RW money fields (start, end, name), then the matching RT fields (start, end)
RW_MONEY = ((188, 198, "wages"), (199, 209, "federal tax"), (210, 220, "SS wages"), (221, 231, "SS tax"),
            (232, 242, "Medicare wages"), (243, 253, "Medicare tax"), (254, 264, "SS tips"))
RT_MONEY = ((10, 24), (25, 39), (40, 54), (55, 69), (70, 84), (85, 99), (100, 114))
EIN_BAD = ("07", "08", "09", "17", "18", "19", "28", "29", "49", "69", "70", "78", "79", "89")
SS_WAGE_CAP = 18450000
SS_TAX_CAP = 1143900


class InputError(Exception):
    pass


class Rec(NamedTuple):
    number: int
    text: str
    whole: bool

    @property
    def ident(self) -> str:
        return self.text[:2]


# (record number, record type, check id, severity, message); number 0 and type "--" mean the whole file
Row = Tuple[int, str, str, str, str]
Rows = List[Row]


class Finding(NamedTuple):
    file: str
    number: int
    kind: str
    check: str
    severity: str
    message: str


class Block:
    def __init__(self, head: Rec) -> None:
        self.head = head
        self.rws: List[Rec] = []
        self.ros: List[Rec] = []
        self.rss: List[Rec] = []
        self.rt: Optional[Rec] = None
        self.ru: Optional[Rec] = None
        self.rv: Optional[Rec] = None


def field(rec: Rec, start: int, end: int) -> str:
    return rec.text[start - 1:end]


def money(rec: Rec, start: int, end: int) -> Optional[int]:
    value = field(rec, start, end)
    return int(value) if value.isascii() and value.isdigit() else None


def dollars(cents: int) -> str:
    return "%d.%02d" % (cents // 100, cents % 100)
