"""OpTable: looks up SIC/XE mnemonics. Only opcode and format are needed for Pass 1."""
from collections import namedtuple

OpInfo = namedtuple("OpInfo", "opcode fmt")

FORMAT1 = {"FIX": 0xC4, "FLOAT": 0xC0, "HIO": 0xF4, "NORM": 0xC8, "SIO": 0xF0, "TIO": 0xF8}

FORMAT2 = {"ADDR": 0x90, "CLEAR": 0xB4, "COMPR": 0xA0, "DIVR": 0x9C, "MULR": 0x98,
           "RMO": 0xAC, "SHIFTL": 0xA4, "SHIFTR": 0xA8, "SUBR": 0x94, "SVC": 0xB0,
           "TIXR": 0xB8}

FORMAT3 = {"ADD": 0x18, "ADDF": 0x58, "AND": 0x40, "COMP": 0x28, "COMPF": 0x88,
           "DIV": 0x24, "DIVF": 0x64, "J": 0x3C, "JEQ": 0x30, "JGT": 0x34,
           "JLT": 0x38, "JSUB": 0x48, "LDA": 0x00, "LDB": 0x68, "LDCH": 0x50,
           "LDF": 0x70, "LDL": 0x08, "LDS": 0x6C, "LDT": 0x74, "LDX": 0x04,
           "LPS": 0xD0, "MUL": 0x20, "MULF": 0x60, "OR": 0x44, "RD": 0xD8,
           "RSUB": 0x4C, "SSK": 0xEC, "STA": 0x0C, "STB": 0x78, "STCH": 0x54,
           "STF": 0x80, "STI": 0xD4, "STL": 0x14, "STS": 0x7C, "STSW": 0xE8,
           "STT": 0x84, "STX": 0x10, "SUB": 0x1C, "SUBF": 0x5C, "TD": 0xE0,
           "TIX": 0x2C, "WD": 0xDC}

DIRECTIVES = {"START", "END", "BYTE", "WORD", "RESB", "RESW", "BASE", "NOBASE",
              "LTORG", "EQU"}


class OpTable:
    def __init__(self):
        self._table = {}
        for table, fmt in ((FORMAT1, 1), (FORMAT2, 2), (FORMAT3, 3)):
            for mnemonic, opcode in table.items():
                self._table[mnemonic] = OpInfo(opcode, fmt)

    def lookup(self, mnemonic):
        """Return OpInfo(opcode, format), or None if the mnemonic is not valid.
        A leading + (format 4) is only valid on format 3 instructions."""
        extended = mnemonic.startswith("+")
        info = self._table.get(mnemonic[1:] if extended else mnemonic)
        if info is None:
            return None
        if extended:
            return OpInfo(info.opcode, 4) if info.fmt == 3 else None
        return info

    def is_format4(self, mnemonic):
        return mnemonic.startswith("+")

    def is_directive(self, mnemonic):
        return mnemonic in DIRECTIVES
