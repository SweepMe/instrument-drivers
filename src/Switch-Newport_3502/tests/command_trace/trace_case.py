"""Switch-Newport_3502 is not traced: it talks to the controller through the vendor .NET library."""

from case import Case

CASE = Case(not_covered="vendor .NET library; no fake")
