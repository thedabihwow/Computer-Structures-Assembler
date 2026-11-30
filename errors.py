"""ErrorHandler: collects (line number, message) pairs and reports them."""


class ErrorHandler:
    def __init__(self):
        self._errors = []

    def report(self, line_number, message):
        self._errors.append((line_number, message))

    def has_errors(self):
        return bool(self._errors)

    def format(self):
        """One 'line N: message' string per error, in line order."""
        return [f"line {n}: {msg}" for n, msg in sorted(self._errors)]
