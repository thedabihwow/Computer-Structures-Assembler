"""Run from the project folder:  python -m unittest discover tests"""
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from assembler import assemble_pass1  # noqa: E402
from parser import Parser  # noqa: E402


def run_source(text):
    folder = tempfile.mkdtemp()
    path = os.path.join(folder, "prog.asm")
    with open(path, "w") as f:
        f.write(text)
    return assemble_pass1(path)


class CopyProgramTest(unittest.TestCase):
    """Addresses from the textbook COPY program (Beck, Fig. 2.5/2.6)."""

    def test_symbols_and_length(self):
        with open(os.path.join(HERE, "..", "examples", "copy.asm")) as f:
            info, symtab, errors, _ = run_source(f.read())
        self.assertFalse(errors.has_errors(), errors.format())
        expected = {"FIRST": 0x0, "CLOOP": 0x6, "ENDFIL": 0x1A, "EOF": 0x2D,
                    "RETADR": 0x30, "LENGTH": 0x33, "BUFFER": 0x36, "RDREC": 0x1036,
                    "RLOOP": 0x1040, "EXIT": 0x1056, "INPUT": 0x105C,
                    "WRREC": 0x105D, "WLOOP": 0x1062, "OUTPUT": 0x1076}
        for label, address in expected.items():
            self.assertEqual(symtab.find(label), address, label)
        self.assertEqual(info.name, "COPY")
        self.assertEqual(info.length, 0x1077)


class SmallCases(unittest.TestCase):
    def test_nonzero_start_is_hex(self):
        info, symtab, errors, _ = run_source("P START 100\nA RESW 1\nB RESB 2\nEND A\n")
        self.assertEqual(info.start, 0x100)
        self.assertEqual(symtab.find("B"), 0x103)
        self.assertEqual(info.length, 5)

    def test_sizes(self):
        _, symtab, _, _ = run_source(
            "P START 0\nA FIX\nB CLEAR X\nC LDA X1\nD +LDA X1\nE BYTE C'AB'\nF WORD 5\nG RSUB\nEND A\n")
        self.assertEqual([symtab.find(s) for s in "BCDEFG"], [1, 3, 6, 10, 12, 15])

    def test_duplicate_symbol(self):
        _, _, errors, _ = run_source("P START 0\nA RESW 1\nA RESW 1\nEND A\n")
        self.assertIn("duplicate symbol 'A'", errors.format()[0])

    def test_invalid_opcode(self):
        _, _, errors, _ = run_source("P START 0\n LDAA X\nEND\n")
        self.assertIn("invalid operation code 'LDAA'", errors.format()[0])

    def test_plus_only_on_format3(self):
        _, _, errors, _ = run_source("P START 0\n +CLEAR X\nEND\n")
        self.assertTrue(errors.has_errors())

    def test_missing_end(self):
        _, _, errors, _ = run_source("P START 0\nA RESW 1\n")
        self.assertIn("missing END", errors.format()[0])

    def test_intermediate_file(self):
        _, _, _, int_path = run_source("P START 0\n. note\nA LDA X\nEND A\n")
        with open(int_path) as f:
            rows = f.read().splitlines()
        self.assertEqual(rows[0], "1|00000|P|START|0|")
        self.assertEqual(rows[1], "2|||.|. note|")
        self.assertEqual(rows[2], "3|00000|A|LDA|X|")


class ParserTest(unittest.TestCase):
    def test_fields_and_quotes(self):
        line = Parser().parse_line("EOF\tBYTE  C'A B'   comment here", 7)
        self.assertEqual((line.label, line.opcode, line.operand), ("EOF", "BYTE", "C'A B'"))
        self.assertEqual(line.comment, "comment here")

    def test_no_label_and_no_operand(self):
        line = Parser().parse_line("        RSUB    return to caller", 1)
        self.assertEqual((line.label, line.opcode, line.operand), ("", "RSUB", ""))


if __name__ == "__main__":
    unittest.main()
