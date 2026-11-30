"""Main: reads the source file, runs Pass 1, prints the SYMTAB and any errors.

Usage:  python assembler.py examples/copy.asm [-o OUTPUT_DIR] [--caret]
Output: <name>.int  (intermediate file written by Pass 1)
        <name>.obj  (object program: H, T, M and E records, written if there are no errors)
"""
import argparse
import os
import sys

from errors import ErrorHandler
from objwriter import ObjectWriter
from optable import OpTable
from parser import Parser
from pass1 import Pass1
from pass2 import Pass2
from symtab import SymbolTable


def assemble_pass1(source_path, out_dir=None):
    """Run Pass 1 on a source file. Returns (info, symtab, errors, int_path)."""
    out_dir = out_dir or os.path.dirname(os.path.abspath(source_path))
    os.makedirs(out_dir, exist_ok=True)
    name = os.path.splitext(os.path.basename(source_path))[0]
    int_path = os.path.join(out_dir, name + ".int")

    with open(source_path) as source:
        raw_lines = source.read().splitlines()

    parser = Parser()
    lines = [parser.parse_line(text, number) for number, text in enumerate(raw_lines, 1)]

    optable, symtab, errors = OpTable(), SymbolTable(), ErrorHandler()
    info = Pass1(optable, symtab, errors).run(lines, int_path)
    return info, symtab, errors, int_path


def assemble(source_path, out_dir=None, separator=""):
    """Run both passes. Returns (info, symtab, errors, int_path, object_lines).
    object_lines is None when Pass 1 found errors, because Pass 2 is skipped."""
    info, symtab, errors, int_path = assemble_pass1(source_path, out_dir)
    if errors.has_errors():
        return info, symtab, errors, int_path, None
    writer = ObjectWriter(separator)
    Pass2(OpTable(), symtab, errors, writer).run(int_path, info)
    return info, symtab, errors, int_path, writer.lines()


def main(argv=None):
    args = argparse.ArgumentParser(description="SIC/XE assembler")
    args.add_argument("source", help="assembly source file")
    args.add_argument("-o", "--out-dir", help="where to write the .int and .obj files")
    args.add_argument("-c", "--caret", action="store_true",
                      help="separate object record fields with ^, like the textbook")
    opts = args.parse_args(argv)

    info, symtab, errors, int_path, object_lines = assemble(
        opts.source, opts.out_dir, "^" if opts.caret else "")

    print(f"Program {info.name or '(unnamed)'}: start {info.start:05X}, length {info.length:X}")
    print("SYMTAB:")
    for label, address in sorted(symtab.items(), key=lambda item: item[1]):
        print(f"  {label:<8}{address:05X}")
    print(f"Intermediate file: {int_path}")

    if object_lines is not None and not errors.has_errors():
        obj_path = os.path.splitext(int_path)[0] + ".obj"
        with open(obj_path, "w") as obj:
            obj.write("\n".join(object_lines) + "\n")
        print(f"Object program: {obj_path}")
        for record in object_lines:
            print("  " + record)

    if errors.has_errors():
        print("Errors:", file=sys.stderr)
        for message in errors.format():
            print("  " + message, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
