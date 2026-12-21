# Python Calculator

A simple Python project with a `Calculator` class for addition, subtraction,
multiplication, and division.

Create a `Calculator` instance and call its `add(a, b)`, `subtract(a, b)`,
`multiply(a, b)`, or `divide(a, b)` method. Division by zero raises
`ZeroDivisionError`.

## Run

From this directory, run:

```bash
python3 -m venv .venv
source .venv/bin/activate
python main.py
```

The script demonstrates addition, subtraction, and multiplication using two
example numbers.

## Test

Run the built-in test suite with:

```bash
python -m unittest discover -s tests
```
