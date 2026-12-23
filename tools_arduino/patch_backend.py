from pathlib import Path

B = Path(r"C:\Users\s.dibenedetto\Desktop\jak\backend")


def patch(rel, pairs):
    p = B / rel
    s = p.read_text(encoding="utf-8")
    for old, new in pairs:
        assert s.count(old) == 1, (rel, old[:80], s.count(old))
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8")


# ---------------------------------------------------------------- puerto
patch("domain/ports/serial_gateway.py", [
    ('"""Puerto ISerialGateway: lo que el negocio necesita del hardware, sin saber cómo.\n\nHoy lo implementa un Arduino por USB; mañana podría ser Ethernet W5500 o MQTT.\n"""',
     '"""Puerto ISerialGateway: lo que el negocio necesita del hardware, sin saber cómo.\n\nHoy lo implementa un Arduino por USB con un transceptor YS-IRTM (NEC); mañana\npodría ser Ethernet W5500, MQTT u otro módulo infrarrojo.\n"""'),
    ("Datos del saludo 'hello' (fw, board, max_pulses) + estado de conexión.",
     "Datos del saludo 'hello' (fw, board, ir) + estado de conexión."),
    ("    async def learn_ir(self) -> tuple[IRSignal, str]:\n        \"\"\"Espera a que el usuario presione un botón. Devuelve (señal, protocolo detectado).\n\n        Lanza HardwareError(code='ir_timeout' | 'ir_overflow' | 'disconnected' | 'timeout').",
     "    async def learn_ir(self) -> IRSignal:\n        \"\"\"Espera a que el usuario presione un botón y devuelve el código NEC recibido.\n\n        Lanza HardwareError(code='ir_timeout' | 'disconnected' | 'timeout')."),
])

# ---------------------------------------------------------------- entidades / excepciones
patch("domain/exceptions.py", [
    ("`code` replica los códigos del contrato serie (ir_timeout, ir_overflow,\n    disconnected) para que",
     "`code` replica los códigos del contrato serie (ir_timeout, ir_module_timeout,\n    disconnected) para que"),
])

# ---------------------------------------------------------------- DTOs API
patch("application/dto/api_models.py", [
    ("    board: str | None = None\n    max_pulses: int | None = None\n",
     "    board: str | None = None\n    ir: str | None = None\n"),
    ("    name: str\n    pulse_count: int\n    freq: int\n    created_at: datetime\n",
     "    name: str\n    protocol: str\n    code: list[int]\n    hex: str\n    created_at: datetime\n"),
    ("            pulse_count=command.signal.pulse_count,\n            freq=command.signal.frequency_khz,\n",
     "            protocol=command.signal.protocol,\n            code=list(command.signal.code),\n            hex=command.signal.hex,\n"),
    ("class CapturedSignalDTO(BaseModel):\n    capture_id: str\n    freq: int\n    pulse_count: int\n    duration_ms: float\n    decoded: str\n    data: list[int]\n",
     "class CapturedSignalDTO(BaseModel):\n    capture_id: str\n    protocol: str\n    code: list[int]   # [addr_hi, addr_lo, cmd]\n    hex: str          # \"00 FF 45\"\n"),
])

# ---------------------------------------------------------------- casos de uso IR
patch("application/use_cases/ir_learning.py", [
    ("    signal: IRSignal\n    decoded: str\n    captured_at: datetime\n",
     "    signal: IRSignal\n    captured_at: datetime\n"),
    ("    def put(self, signal: IRSignal, decoded: str) -> CapturedDraft:\n        self._purge()\n        draft = CapturedDraft(secrets.token_urlsafe(8), signal, decoded, self._clock.now())",
     "    def put(self, signal: IRSignal) -> CapturedDraft:\n        self._purge()\n        draft = CapturedDraft(secrets.token_urlsafe(8), signal, self._clock.now())"),
    ("                signal, decoded = await self._gateway.learn_ir()",
     "                signal = await self._gateway.learn_ir()"),
    ("            draft = self._drafts.put(signal, decoded)", "            draft = self._drafts.put(signal)"),
    ('                    "pulse_count": signal.pulse_count,', '                    "hex": signal.hex,'),
])

patch("presentation/api/routers/appliances.py", [
    ("        freq=draft.signal.frequency_khz,\n        pulse_count=draft.signal.pulse_count,\n        duration_ms=round(draft.signal.duration_ms, 1),\n        decoded=draft.decoded,\n        data=list(draft.signal.pulses),\n",
     "        protocol=draft.signal.protocol,\n        code=list(draft.signal.code),\n        hex=draft.signal.hex,\n"),
])

# ---------------------------------------------------------------- persistencia
patch("infrastructure/persistence/database.py", [
    ("    freq          INTEGER NOT NULL,\n    pulses        TEXT    NOT NULL,        -- JSON: [9000,4500,560,560,560]\n",
     "    protocol      TEXT    NOT NULL DEFAULT 'NEC',\n    code          TEXT    NOT NULL,        -- JSON: [0,255,69] = addr_hi, addr_lo, cmd\n"),
])
patch("infrastructure/persistence/sqlite_repositories.py", [
    ("            command.signal.frequency_khz,\n            json.dumps(list(command.signal.pulses)),\n",
     "            command.signal.protocol,\n            json.dumps(list(command.signal.code)),\n"),
    ('"INSERT INTO commands (appliance_id, name, freq, pulses, created_at) VALUES (?, ?, ?, ?, ?)"',
     '"INSERT INTO commands (appliance_id, name, protocol, code, created_at) VALUES (?, ?, ?, ?, ?)"'),
    ('"UPDATE commands SET appliance_id = ?, name = ?, freq = ?, pulses = ?, created_at = ? WHERE id = ?"',
     '"UPDATE commands SET appliance_id = ?, name = ?, protocol = ?, code = ?, created_at = ? WHERE id = ?"'),
    ('            signal=IRSignal.from_list(row["freq"], json.loads(row["pulses"])),',
     '            signal=IRSignal.from_bytes(json.loads(row["code"])),'),
])

# ---------------------------------------------------------------- adaptador serie
patch("infrastructure/hardware/arduino_serial_adapter.py", [
    ('            info.update(fw=self._hello.fw, board=self._hello.board, max_pulses=self._hello.max_pulses)',
     '            info.update(fw=self._hello.fw, board=self._hello.board, ir=self._hello.ir)'),
    ("    async def learn_ir(self) -> tuple[IRSignal, str]:", "    async def learn_ir(self) -> IRSignal:"),
    ("        return IRSignal.from_list(captured.freq, captured.data), captured.decoded",
     "        return IRSignal.from_bytes(captured.code)"),
    ('''        max_pulses = self._hello.max_pulses if self._hello else None
        if max_pulses is not None and signal.pulse_count > max_pulses:
            raise HardwareError(
                "ir_too_long", f"La trama tiene {signal.pulse_count} pulsos y la placa admite {max_pulses}"
            )
        timeout_s = ACK_TIMEOUT_S + signal.pulse_count * SEND_TIMEOUT_PER_PULSE_S
        command = IrSendCommand(id=next(self._ids), freq=signal.frequency_khz, data=list(signal.pulses))
        await self._request(command, timeout_s)''',
     '''        command = IrSendCommand(id=next(self._ids), code=list(signal.code))
        await self._request(command, ACK_TIMEOUT_S)'''),
    ("SEND_TIMEOUT_PER_PULSE_S = 0.002  # tramas largas tardan más en transmitirse por USB y por IR\n", ""),
    ("    mientras emite IR (hasta ~150 ms) no lee el puerto: si le mandáramos otro\n    ir_send en ese momento, perdería caracteres.",
     "    mientras espera la confirmación del YS-IRTM (hasta 500 ms) no lee el puerto:\n    si le mandáramos otro ir_send en ese momento, perdería caracteres."),
])

# ---------------------------------------------------------------- main: códigos de error
patch("presentation/main.py", [
    ('''    "ir_overflow": 422,
    "ir_too_long": 422,
    "ir_empty": 422,
''', '''    "bad_code": 422,
    "ir_module_timeout": 502,
'''),
])
print("backend patched")
