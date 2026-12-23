"""Excepciones del dominio: describen problemas de negocio, no de frameworks."""


class DomainError(Exception):
    """Base de todos los errores del dominio."""


class InvalidValueError(DomainError):
    """Un valor viola una regla del dominio (ej. umbral de CO2 incoherente)."""


class NotFoundError(DomainError):
    """La entidad pedida no existe."""


class AccessDeniedError(DomainError):
    """La identidad no está autorizada a usar el sistema."""


class HardwareError(DomainError):
    """El dispositivo físico no pudo cumplir la orden.

    `code` replica los códigos del contrato serie (ir_timeout, ir_module_timeout,
    disconnected) para que el frontend pueda mostrar mensajes humanos.
    """

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code
        self.detail = detail
