"""Parser: splits a source line into label, opcode, operand and comment.

Fields are separated by spaces or tabs, so the source does not have to sit in
fixed columns. Quoted operands such as C'A B' may contain spaces.
"""
import re
from dataclasses import dataclass

# Instructions and directives that never take an operand; anything after them is a comment.
NO_OPERAND = {"RSUB", "LTORG", "NOBASE", "FIX", "FLOAT", "HIO", "NORM", "SIO", "TIO"}
LABEL_RE = re.compile(r"^[A-Z][A-Z0-9_]*$")


@dataclass
class SourceLine:
    number: int
    raw: str
    label: str = ""
    opcode: str = ""
    operand: str = ""
    comment: str = ""
    is_comment: bool = False
    error: str = ""


class Parser:
    def parse_line(self, raw, number):
        text = raw.rstrip("\r\n")
        stripped = text.strip()
        if not stripped or stripped.startswith("."):
            return SourceLine(number, text, comment=stripped, is_comment=True)

        label = ""
        i = 0
        if text[0] not in " \t":
            label, i = self._next_token(text, 0)
        opcode, i = self._next_token(text, i)

        line = SourceLine(number, text, label=label.upper(), opcode=opcode.upper())
        if label and not LABEL_RE.match(line.label):
            line.error = f"invalid label '{label}'"

        if line.opcode.lstrip("+") in NO_OPERAND:
            rest = text[i:]
        else:
            operand, i = self._next_token(text, i)
            line.operand = self._normalize(operand)
            rest = text[i:]
        line.comment = rest.strip()
        return line

    @staticmethod
    def parse_byte_operand(operand):
        """Turn C'EOF' or X'F1' into bytes. Raises ValueError if it is malformed."""
        match = re.fullmatch(r"([CX])'(.*)'", operand)
        if not match:
            raise ValueError(f"invalid BYTE operand '{operand}'")
        kind, body = match.groups()
        if not body:
            raise ValueError("BYTE operand is empty")
        if kind == "C":
            try:
                return body.encode("ascii")
            except UnicodeEncodeError:
                raise ValueError("character constant must be ASCII")
        if len(body) % 2:
            raise ValueError("hex constant needs an even number of digits")
        try:
            return bytes.fromhex(body)
        except ValueError:
            raise ValueError(f"invalid hex constant '{body}'")

    @staticmethod
    def _next_token(text, i):
        n = len(text)
        while i < n and text[i] in " \t":
            i += 1
        start, in_quote = i, False
        while i < n:
            c = text[i]
            if c == "'":
                in_quote = not in_quote
            elif c in " \t" and not in_quote:
                break
            i += 1
        return text[start:i], i

    @staticmethod
    def _normalize(operand):
        """Uppercase everything except text inside quotes."""
        out, in_quote = [], False
        for c in operand:
            if c == "'":
                in_quote = not in_quote
            out.append(c if in_quote else c.upper())
        return "".join(out)
