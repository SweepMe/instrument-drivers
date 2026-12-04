"""Switch-Bentham_418F is not traced: it talks to the chopper through the Bentham DLL with ctypes buffers."""

from case import Case

CASE = Case(not_covered="Bentham SDK DLL via ctypes with output buffers; compared with a fake DLL instead")
