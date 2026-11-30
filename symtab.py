"""SymbolTable (SYMTAB): label -> address."""


class SymbolTable:
    def __init__(self):
        self._symbols = {}

    def insert(self, label, address):
        """Add a label. Returns False (and changes nothing) if it already exists."""
        if label in self._symbols:
            return False
        self._symbols[label] = address
        return True

    def find(self, label):
        """Return the label's address, or None if it is not defined."""
        return self._symbols.get(label)

    def is_duplicate(self, label):
        return label in self._symbols

    def items(self):
        return self._symbols.items()

    def __len__(self):
        return len(self._symbols)
