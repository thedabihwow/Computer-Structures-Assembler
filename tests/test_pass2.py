"""Run from the project folder:  python -m unittest discover tests"""
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from assembler import assemble  # noqa: E402


def run(text):
    """Assemble source text. Returns (object_lines, errors)."""
    folder = tempfile.mkdtemp()
    path = os.path.join(folder, "prog.asm")
    with open(path, "w") as f:
        f.write(text)
    _, _, errors, _, lines = assemble(path)
    return lines, errors


def text_records(lines):
    return [r for r in lines if r.startswith("T")]


COPY_EXPECTED = [
    "H" + "COPY  " + "000000" + "001077",
    "T0000001D17202D69202D4B1010360320262900003320074B10105D3F2FEC032010",
    "T00001D130F20160100030F200D4B10105D3E2003454F46",
    "T0010361DB410B400B44075101000E32019332FFADB2013A00433200857C003B850",
    "T0010531D3B2FEA1340004F0000F1B410774000E32011332FFA53C003DF2008B850",
    "T001070073B2FEF4F000005",
    "M00000705",
    "M00001405",
    "M00002705",
    "E000000",
]


class CopyProgramTest(unittest.TestCase):
    def test_full_object_program(self):
        with open(os.path.join(HERE, "..", "examples", "copy.asm")) as f:
            lines, errors = run(f.read())
        self.assertFalse(errors.has_errors(), errors.format())
        self.assertEqual(lines, COPY_EXPECTED)


class InstructionTests(unittest.TestCase):
    def code(self, body, prefix="P START 0\n", suffix=" END\n"):
        lines, errors = run(prefix + body + suffix)
        self.assertFalse(errors.has_errors(), errors.format())
        return "".join(r[9:] for r in text_records(lines))

    def test_formats_1_and_2(self):
        self.assertEqual(self.code(" FIX\n CLEAR X\n COMPR A,S\n SHIFTL T,4\n SVC 3\n"),
                         "C4" + "B410" + "A004" + "A453" + "B030")

    def test_addressing_modes(self):
        # LDA at 0: simple, immediate number, indirect, indexed (all PC-relative or direct)
        self.assertEqual(self.code(" LDA #5\n", suffix=" END\n"), "010005")
        self.assertEqual(self.code(" LDA V\n LDA @V\n LDA V,X\nV WORD 0\n"),
                         "032006" + "022003" + "03A000" + "000000")

    def test_format4_and_modification_record(self):
        lines, errors = run("P START 0\n +JSUB V\nV WORD 1\n END\n")
        self.assertEqual(lines[1], "T000000" + "07" + "4B100004" + "000001")
        self.assertIn("M00000105", lines)

    def test_immediate_format4_constant_has_no_m_record(self):
        lines, _ = run("P START 0\n +LDT #4096\n END\n")
        self.assertEqual(lines[1], "T000000" + "04" + "75101000")
        self.assertFalse([r for r in lines if r.startswith("M")])

    def test_base_relative(self):
        # target is 0x2000 bytes away: only base-relative works
        src = "P START 0\n +LDB #B1\n BASE B1\n LDA T1\n RESB 8192\nB1 WORD 0\nT1 WORD 0\n END\n"
        lines, errors = run(src)
        self.assertFalse(errors.has_errors(), errors.format())
        self.assertIn("034003", "".join(text_records(lines)))  # b=1 (flags 4), disp 3

    def test_text_record_splits_at_30_bytes_and_at_gaps(self):
        lines, _ = run("P START 0\n" + " WORD 1\n" * 11 + " RESB 4\n WORD 2\n END\n")
        records = text_records(lines)
        self.assertEqual([r[7:9] for r in records], ["1E", "03", "03"])
        self.assertEqual(records[2][1:7], "000025")  # after 33 bytes + RESB 4

    def test_end_operand_sets_first_instruction(self):
        lines, _ = run("P START 100\n WORD 1\nGO RSUB\n END GO\n")
        self.assertEqual(lines[-1], "E000103")


class ErrorTests(unittest.TestCase):
    def test_undefined_symbol(self):
        _, errors = run("P START 0\n LDA NOPE\n END\n")
        self.assertIn("undefined symbol 'NOPE'", errors.format()[0])

    def test_displacement_out_of_range_without_base(self):
        _, errors = run("P START 0\n LDA FAR\n RESB 5000\nFAR WORD 0\n END\n")
        self.assertIn("displacement out of range", errors.format()[0])

    def test_invalid_register(self):
        _, errors = run("P START 0\n CLEAR Q\n END\n")
        self.assertIn("invalid register 'Q'", errors.format()[0])

    def test_pass1_errors_skip_pass2(self):
        lines, errors = run("P START 0\n BOGUS X\n END\n")
        self.assertIsNone(lines)
        self.assertTrue(errors.has_errors())


if __name__ == "__main__":
    unittest.main()
