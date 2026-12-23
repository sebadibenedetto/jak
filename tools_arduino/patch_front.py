from pathlib import Path

R = Path(r"C:\Users\s.dibenedetto\Desktop\jak")


def patch(rel, pairs):
    p = R / rel
    s = p.read_text(encoding="utf-8")
    for old, new in pairs:
        assert s.count(old) == 1, (rel, old[:80], s.count(old))
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8")


patch("frontend/src/domain/models.ts", [
    ("//  Los nombres de campo (co2, temp, hum, node, rssi, freq, data) son IDÉNTICOS",
     "//  Los nombres de campo (co2, temp, hum, node, rssi, protocol, code, hex) son IDÉNTICOS"),
    ("  max_pulses?: number | null;\n", "  ir?: string | null; // módulo infrarrojo, p. ej. \"YS-IRTM\"\n"),
    ("  name: string;\n  pulse_count: number;\n  freq: number;\n  created_at: string;\n",
     "  name: string;\n  protocol: string; // \"NEC\"\n  code: number[]; // [addr_hi, addr_lo, cmd]\n  hex: string; // \"00 FF 45\"\n  created_at: string;\n"),
    ("export interface CapturedSignal {\n  capture_id: string;\n  freq: number;\n  pulse_count: number;\n  duration_ms: number;\n  decoded: string;\n  data: number[];\n}",
     "/** Código NEC capturado por el YS-IRTM, pendiente de probar y guardar. */\nexport interface CapturedSignal {\n  capture_id: string;\n  protocol: string; // \"NEC\"\n  code: number[]; // [addr_hi, addr_lo, cmd]\n  hex: string; // \"00 FF 45\"\n}"),
    ("      pulse_count?: number;\n", "      hex?: string;\n"),
])

patch("frontend/src/application/useIrLearning.ts", [
    ('  ir_timeout: "No llegó ninguna señal. Acercá el control (5–30 cm) y presioná el botón con firmeza.",\n'
     '  ir_overflow: "La señal es más larga de lo que entra en la memoria del Arduino Uno/Nano. Usá un Arduino Mega.",\n'
     '  ir_too_long: "La señal es más larga de lo que esta placa puede emitir. Usá un Arduino Mega.",\n',
     '  ir_timeout:\n'
     '    "No llegó ningún código. Acercá el control (5–30 cm) al módulo YS-IRTM. Si igual no responde, " +\n'
     '    "probablemente tu control no usa el protocolo NEC y este módulo no puede aprenderlo.",\n'
     '  ir_module_timeout: "El módulo YS-IRTM no confirmó el envío. Revisá TXD/RXD (cruzados), 5V y GND.",\n'
     '  bad_code: "El código guardado no es válido (deben ser 3 bytes NEC).",\n'),
    ("      if (event.status === \"captured\") setLiveMessage(`¡Señal recibida! ${event.pulse_count} pulsos`);",
     "      if (event.status === \"captured\") setLiveMessage(`¡Código recibido! NEC ${event.hex}`);"),
])

patch("frontend/src/presentation/pages/IRSetupWizardPage.tsx", [
    ('                <strong>¡Señal capturada!</strong> {learning.signal.pulse_count} pulsos · {learning.signal.freq} kHz ·{" "}\n'
     '                {learning.signal.duration_ms.toFixed(0)} ms\n'
     '                {learning.signal.decoded !== "UNKNOWN" && <> · protocolo {learning.signal.decoded}</>}\n',
     '                <strong>¡Señal capturada!</strong> {learning.signal.protocol} · {learning.signal.hex}\n'),
    ("              <p>Tené a mano el control remoto original. Cuando toques “Escuchar”, tenés 15 segundos.</p>",
     "              <p>Tené a mano el control remoto original. Cuando toques “Escuchar”, tenés 15 segundos.</p>\n"
     "              <p className=\"muted\">Solo controles con protocolo NEC (la mayoría de TVs, ventiladores, tiras LED y audio).</p>"),
])

# ------------------------------------------------------------------ consola
patch("consola/consola.py", [
    ('''    pulses: list[int] = reply["data"]
    print(f"✓ ¡Señal capturada! {len(pulses)} pulsos · protocolo detectado: {reply.get('decoded')}")
    print(f"  Primeros pulsos (µs): {pulses[:8]}")
    buttons = load_buttons(buttons_file)
    buttons[name] = {"freq": reply.get("freq", 38), "data": pulses, "decoded": reply.get("decoded")}''',
     '''    code: list[int] = reply["code"]
    print(f"✓ ¡Código capturado! NEC {reply.get('hex') or format_hex(code)}")
    buttons = load_buttons(buttons_file)
    buttons[name] = {"protocol": "NEC", "code": code}'''),
    ('''        print(f"  {index}. {name}  ({len(buttons[name]['data'])} pulsos)")''',
     '''        print(f"  {index}. {name}  (NEC {format_hex(buttons[name]['code'])})")'''),
    ('''    max_pulses = (link.hello or {}).get("max_pulses")
    if max_pulses is not None and len(button["data"]) > max_pulses:
        print(f"⚠ La trama tiene {len(button['data'])} pulsos y esta placa admite {max_pulses}.")
    link.drain()
    request_id = link.send("ir_send", freq=button["freq"], data=button["data"])''',
     '''    link.drain()
    request_id = link.send("ir_send", code=button["code"])'''),
    ('''        print(f"Conectado: firmware {link.hello['fw']} en placa '{link.hello['board']}' "
              f"(máx. {link.hello['max_pulses']} pulsos IR)")''',
     '''        print(f"Conectado: firmware {link.hello['fw']} en placa '{link.hello['board']}' "
              f"(infrarrojo: {link.hello.get('ir', '?')})")'''),
    ('''# ------------------------------------------------------------------ indicadores''',
     '''def format_hex(code: list[int]) -> str:
    return " ".join(f"{byte:02X}" for byte in code)


# ------------------------------------------------------------------ indicadores'''),
    ('''    print("👉 Apuntá el control al receptor KY-022 (a 5–30 cm) y presioná el botón UNA vez...")''',
     '''    print("👉 Apuntá el control al módulo YS-IRTM (a 5–30 cm) y presioná el botón UNA vez.")'''),
    ('''  2. Grabar un botón de un control remoto físico y guardarlo en un JSON local.''',
     '''  2. Grabar un botón de un control remoto físico (protocolo NEC) en un JSON local.'''),
])
print("front + consola patched")
