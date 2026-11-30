"""Main: reads the source file, runs Pass 1, prints the SYMTAB and any errors.

Usage:  python assembler.py examples/copy.asm [-o OUTPUT_DIR]
Output: <name>.int  (intermediate file, read by Pass 2 once it exists)
"""
import argparse
import os
import sys

from errors import ErrorHandler
from optable import OpTable
from parser import Parser
from pass1 import Pass1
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


def main(argv=None):
    args = argparse.ArgumentParser(description="SIC/XE assembler (Pass 1 only for now)")
    args.add_argument("source", help="assembly source file")
    args.add_argument("-o", "--out-dir", help="where to write the .int file")
    opts = args.parse_args(argv)

    info, symtab, errors, int_path = assemble_pass1(opts.source, opts.out_dir)

    print(f"Program {info.name or '(unnamed)'}: start {info.start:05X}, length {info.length:X}")
    print("SYMTAB:")
    for label, address in sorted(symtab.items(), key=lambda item: item[1]):
        print(f"  {label:<8}{address:05X}")
    print(f"Intermediate file: {int_path}")

    if errors.has_errors():
        print("Errors:", file=sys.stderr)
        for message in errors.format():
            print("  " + message, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
