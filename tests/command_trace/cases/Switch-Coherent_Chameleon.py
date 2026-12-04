"""Command trace of Switch-Coherent_Chameleon over COM: three wavelengths, shutter closed while tuning."""

from case import Case

_wavelength = {"nm": "700"}


def _set_wavelength(command: str) -> str:
    """Remember the wavelength set; the laser answers a command with an empty line."""
    _wavelength["nm"] = command.split("=")[1]
    return ""


CASE = Case(
    port="COM5",
    parameters={"Modelock search timeout in s": "10.0", "Alignment mode": False},
    values=[700, 750, 800],
    store=False,
    answers=[
        (r"^WAVELENGTH=\d+$", _set_wavelength),
        (r"^(ECHO|PROMPT|SHUTTER|ALIGN|Laser|HM)=\d+$", ""),
        (r"^\?S$", "1"),
        (r"^\?K$", "1"),
        (r"^\?L$", "1"),
        (r"^\?F$", "System OK"),
        (r"^\?VW$", lambda _command: _wavelength["nm"]),
        (r"^\?ALIGN$", "0"),
        (r"^\?TS$", "0"),
        (r"^\?MDLK$", "1"),
        (r"^PRINT UF POWER$", "1234.56"),
        (r"^\?SN$", "SN0001"),
    ],
)
