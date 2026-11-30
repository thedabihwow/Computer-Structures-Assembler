"""Pass 1: assign an address to every line, build the SYMTAB, write the intermediate file.

Intermediate file: one line per source line, fields separated by '|':
    line number | address (hex) | label | opcode | operand | error

Not supported yet (planned for later): literals (=C'EOF', LTORG pool) and EQU.
"""
from dataclasses import dataclass

from parser import Parser

NO_OPERAND_OK = {"RSUB"}  # format 3 instructions that may omit their operand


@dataclass
class ProgramInfo:
    name: str = ""
    start: int = 0
    length: int = 0


class Pass1:
    def __init__(self, optable, symtab, errors):
        self.optable = optable
        self.symtab = symtab
        self.errors = errors

    def run(self, lines, int_path):
        """Process parsed SourceLines. Returns ProgramInfo and writes int_path."""
        info = ProgramInfo()
        locctr = 0
        first_statement = True
        ended = False
        rows = []

        for line in lines:
            if line.is_comment:
                rows.append((line.number, None, "", ".", line.comment, ""))
                continue
            if ended:
                self.errors.report(line.number, "statement after END ignored")
                continue

            problems = [line.error] if line.error else []
            op = line.opcode

            if first_statement:
                first_statement = False
                if op == "START":
                    info.start = self._start_address(line, problems)
                    info.name = line.label
                    locctr = info.start
                    self._finish(rows, line, locctr, problems)
                    continue
                # no START: the program begins at address 0

            if line.label and op != "EQU":
                if not self.symtab.insert(line.label, locctr):
                    problems.append(f"duplicate symbol '{line.label}'")

            size = self._size_of(line, locctr, problems)
            address = locctr
            locctr += size
            if op == "END":
                ended = True
                info.length = locctr - info.start
            self._finish(rows, line, address, problems)

        if not ended:
            self.errors.report(rows[-1][0] if rows else 0, "missing END statement")
            info.length = locctr - info.start
        if locctr > 0x100000:
            self.errors.report(0, "program does not fit in SIC/XE memory (1 MB)")

        self._write(int_path, rows)
        return info

    # ----- helpers -----

    def _start_address(self, line, problems):
        try:
            value = int(line.operand or "0", 16)
        except ValueError:
            problems.append(f"invalid START address '{line.operand}' (must be hex)")
            return 0
        if not 0 <= value <= 0xFFFFF:
            problems.append("START address out of range")
            return 0
        return value

    def _size_of(self, line, locctr, problems):
        """Bytes this line adds to LOCCTR. Adds a message to problems if the line is bad."""
        op, operand = line.opcode, line.operand
        if not op:
            problems.append("missing opcode")
            return 0
        if op == "START":
            problems.append("START must be the first statement")
            return 0
        if op in ("END", "BASE", "NOBASE", "LTORG"):
            return 0
        if op == "EQU":
            problems.append("EQU is not supported yet")
            return 0

        if op in ("BYTE", "WORD", "RESB", "RESW"):
            if not operand:
                problems.append(f"{op} needs an operand")
                return 0
            if op == "WORD":
                return 3
            if op == "BYTE":
                try:
                    return len(Parser.parse_byte_operand(operand))
                except ValueError as exc:
                    problems.append(str(exc))
                    return 0
            if not operand.isdigit():
                problems.append(f"{op} count must be a decimal number")
                return 0
            return int(operand) if op == "RESB" else 3 * int(operand)

        found = self.optable.lookup(op)
        if found is None:
            problems.append(f"invalid operation code '{op}'")
            return 0
        if found.fmt != 1 and not operand and op.lstrip("+") not in NO_OPERAND_OK:
            problems.append(f"{op} needs an operand")
        return found.fmt

    def _finish(self, rows, line, address, problems):
        message = "; ".join(problems)
        if message:
            self.errors.report(line.number, message)
        rows.append((line.number, address, line.label, line.opcode, line.operand, message))

    @staticmethod
    def _write(path, rows):
        with open(path, "w") as out:
            for number, address, label, opcode, operand, error in rows:
                addr = "" if address is None else f"{address:05X}"
                error = error.replace("|", "/")
                out.write(f"{number}|{addr}|{label}|{opcode}|{operand}|{error}\n")
