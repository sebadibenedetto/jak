"""Caso de uso SendIRCommand: dispara un botón guardado y registra el último estado."""
from __future__ import annotations

from dataclasses import dataclass

from domain.entities import Appliance, RemoteCommand
from domain.exceptions import NotFoundError
from domain.ports import IApplianceRepository, IClock, ICommandRepository, IEventPublisher, ISerialGateway


@dataclass(frozen=True)
class SendResult:
    appliance: Appliance
    command: RemoteCommand


class SendIRCommand:
    def __init__(
        self,
        gateway: ISerialGateway,
        appliances: IApplianceRepository,
        commands: ICommandRepository,
        events: IEventPublisher,
        clock: IClock,
    ) -> None:
        self._gateway = gateway
        self._appliances = appliances
        self._commands = commands
        self._events = events
        self._clock = clock

    async def execute(self, command_id: int, origin: str = "user") -> SendResult:
        command = self._commands.get(command_id)
        if command is None:
            raise NotFoundError(f"No existe el comando {command_id}")
        appliance = self._appliances.get(command.appliance_id)
        if appliance is None:
            raise NotFoundError(f"No existe el equipo {command.appliance_id}")

        await self._gateway.send_ir(command.signal)  # HardwareError se propaga al llamador

        now = self._clock.now()
        appliance.register_command(command.name, now)
        self._appliances.save(appliance)
        await self._events.publish(
            {
                "type": "command_sent",
                "appliance_id": appliance.id,
                "command_id": command.id,
                "command_name": command.name,
                "origin": origin,  # "user" o "automation"
                "at": now.isoformat(),
            }
        )
        return SendResult(appliance, command)
