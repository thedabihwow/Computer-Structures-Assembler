"""Pass 2: read the intermediate file and generate object code.

Handles formats 1-4, simple/immediate/indirect/indexed addressing, PC-relative and
base-relative displacements, BYTE, WORD, BASE/NOBASE, and the H/T/M/E records.

Not supported yet (planned for later): literals and EQU. Operands may be a decimal
number, a symbol, '*', or SYMBOL+number / SYMBOL-number.
"""
import re

from optable import REGISTERS
from parser import Parser

OPERAND_RE = re.compile(r"^([A-Z][A-Z0-9_]*|\*|\d+)(?:([+-])(\d+))?$")


class AsmError(Exception):
    """A problem on one line; the message is reported with that line's number."""


class Pass2:
    def __init__(self, optable, symtab, errors, writer):
        self.optable = optable
        self.symtab = symtab
        self.errors = errors
        self.writer = writer

    def run(self, int_path, info):
        base = None
        first_executable = info.start
        self.writer.write_header(info.name, info.start, info.length)

        for number, address, _label, opcode, operand, error in self._read(int_path):
            if opcode == "." or error:
                continue
            try:
                if opcode in ("START", "LTORG", "RESB", "RESW"):
                    continue
                if opcode == "BASE":
                    base = self._value(operand, address)[0]
                elif opcode == "NOBASE":
                    base = None
                elif opcode == "END":
                    if operand:
                        first_executable = self._value(operand, address)[0]
                elif opcode == "BYTE":
                    self.writer.write_text(address, Parser.parse_byte_operand(operand).hex().upper())
                elif opcode == "WORD":
                    self._word(address, operand)
                else:
                    self.writer.write_text(address, self._instruction(opcode, operand, address, base))
            except (AsmError, ValueError) as exc:
                self.errors.report(number, str(exc))

        self.writer.write_end(first_executable)

    # ----- directives -----

    def _word(self, address, operand):
        value, relocatable = self._value(operand, address)
        if not -(1 << 23) <= value < (1 << 24):
            raise AsmError("WORD value does not fit in 3 bytes")
        self.writer.write_text(address, f"{value & 0xFFFFFF:06X}")
        if relocatable:
            self.writer.write_modification(address, 6)

    # ----- instructions -----

    def _instruction(self, opcode, operand, address, base):
        info = self.optable.lookup(opcode)
        if info.fmt == 1:
            return f"{info.opcode:02X}"
        if info.fmt == 2:
            return self._format2(opcode, info.opcode, operand)
        return self._format34(opcode, info, operand, address, base)

    def _format2(self, mnemonic, opcode, operand):
        parts = [p.strip() for p in operand.split(",")]
        if mnemonic in ("CLEAR", "TIXR"):
            self._expect(mnemonic, parts, 1)
            r1, r2 = self._register(parts[0]), 0
        elif mnemonic == "SVC":
            self._expect(mnemonic, parts, 1)
            r1, r2 = self._number(parts[0], 0, 15), 0
        elif mnemonic in ("SHIFTL", "SHIFTR"):
            self._expect(mnemonic, parts, 2)
            r1, r2 = self._register(parts[0]), self._number(parts[1], 1, 16) - 1
        else:
            self._expect(mnemonic, parts, 2)
            r1, r2 = self._register(parts[0]), self._register(parts[1])
        return f"{opcode:02X}{r1:X}{r2:X}"

    def _format34(self, mnemonic, info, operand, address, base):
        extended = info.fmt == 4
        mode, body, indexed = self._split_operand(operand)
        if indexed and mode != "simple":
            raise AsmError("indexed addressing cannot be combined with # or @")
        if body.startswith("="):
            raise AsmError("literals are not supported yet")

        n, i = {"simple": (1, 1), "immediate": (0, 1), "indirect": (1, 0)}[mode]
        x, b, p = int(indexed), 0, 0
        value, relocatable = self._value(body, address) if body else (0, False)

        if extended:
            if not 0 <= value <= 0xFFFFF:
                raise AsmError("address does not fit in 20 bits")
            disp = value
            if relocatable:
                self.writer.write_modification(address + 1, 5)
        elif not relocatable:
            low = -2048 if mode == "immediate" else 0
            if not low <= value <= 4095:
                raise AsmError(f"value {value} does not fit in 12 bits; use format 4 (+)")
            disp = value & 0xFFF
        else:
            pc_disp = value - (address + 3)
            if -2048 <= pc_disp <= 2047:
                p, disp = 1, pc_disp & 0xFFF
            elif base is not None and 0 <= value - base <= 4095:
                b, disp = 1, value - base
            else:
                raise AsmError("displacement out of range; use format 4 (+) or set BASE")

        first_byte = info.opcode | (n << 1) | i
        flags = (x << 3) | (b << 2) | (p << 1) | int(extended)
        if extended:
            return f"{first_byte:02X}{flags:X}{disp:05X}"
        return f"{first_byte:02X}{flags:X}{disp:03X}"

    # ----- small helpers -----

    @staticmethod
    def _split_operand(operand):
        mode, indexed, body = "simple", False, operand
        if body.endswith(",X"):
            indexed, body = True, body[:-2]
        if body.startswith("#"):
            mode, body = "immediate", body[1:]
        elif body.startswith("@"):
            mode, body = "indirect", body[1:]
        return mode, body.strip(), indexed

    def _value(self, text, address):
        """Return (value, relocatable). Numbers are absolute; symbols and * are relocatable."""
        match = OPERAND_RE.match(text)
        if not match:
            raise AsmError(f"invalid operand '{text}'")
        term, sign, offset = match.groups()
        if term.isdigit():
            value, relocatable = int(term), False
        elif term == "*":
            value, relocatable = address, True
        else:
            value = self.symtab.find(term)
            if value is None:
                raise AsmError(f"undefined symbol '{term}'")
            relocatable = True
        if sign:
            value += int(offset) if sign == "+" else -int(offset)
        return value, relocatable

    @staticmethod
    def _expect(mnemonic, parts, count):
        if len(parts) != count or not all(parts):
            raise AsmError(f"{mnemonic} needs {count} operand(s)")

    @staticmethod
    def _register(name):
        if name not in REGISTERS:
            raise AsmError(f"invalid register '{name}'")
        return REGISTERS[name]

    @staticmethod
    def _number(text, low, high):
        if not text.isdigit() or not low <= int(text) <= high:
            raise AsmError(f"'{text}' must be a number from {low} to {high}")
        return int(text)

    @staticmethod
    def _read(int_path):
        """Yield (line number, address, label, opcode, operand, error) from the .int file."""
        with open(int_path) as f:
            for row in f:
                parts = row.rstrip("\n").split("|")
                number, addr, label, opcode = parts[:4]
                operand = "|".join(parts[4:-1])
                yield int(number), (int(addr, 16) if addr else None), label, opcode, operand, parts[-1]
