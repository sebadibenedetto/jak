"""Value Object IRSignal: un código infrarrojo NEC tal como lo maneja el YS-IRTM.

El transceptor YS-IRTM trabaja con 3 bytes "útiles" del protocolo NEC:
  * address_high y address_low: identifican al equipo (marca/modelo),
  * command: identifica el botón.
El cuarto byte de NEC (comando invertido) lo calcula y verifica el propio módulo.
"""
from __future__ import annotations

from dataclasses import dataclass

from domain.exceptions import InvalidValueError

PROTOCOL_NEC = "NEC"


@dataclass(frozen=True)
class IRSignal:
    address_high: int
    address_low: int
    command: int
    protocol: str = PROTOCOL_NEC

    def __post_init__(self) -> None:
        if self.protocol != PROTOCOL_NEC:
            raise InvalidValueError("El YS-IRTM solo admite el protocolo NEC")
        for name in ("address_high", "address_low", "command"):
            value = getattr(self, name)
            if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= 255:
                raise InvalidValueError(f"{name} debe ser un byte (0..255), llegó {value!r}")

    @classmethod
    def from_bytes(cls, code: list[int] | tuple[int, ...]) -> "IRSignal":
        if len(code) != 3:
            raise InvalidValueError("Un código NEC del YS-IRTM tiene exactamente 3 bytes")
        return cls(address_high=code[0], address_low=code[1], command=code[2])

    @property
    def code(self) -> tuple[int, int, int]:
        """Los 3 bytes en el orden del contrato serie: [addr_hi, addr_lo, cmd]."""
        return (self.address_high, self.address_low, self.command)

    @property
    def hex(self) -> str:
        """Representación legible, igual a la que imprime el firmware: "00 FF 45"."""
        return " ".join(f"{byte:02X}" for byte in self.code)
