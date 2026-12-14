#!/usr/bin/env python3
"""Arma el manual final insertando el código real del repositorio y lo audita.

    python manual/build_manual.py                   # genera MANUAL_CENTRAL_DE_CONFORT.md
    python manual/build_manual.py --check-mermaid   # además valida cada diagrama con mermaid-cli

Marcador en las fuentes (manual/src/*.md):
    {{include:ruta/relativa/al/repo|lenguaje}}

Auditoría automática (falla con código de salida 1):
  * Cero código truncado: ningún bloque de código puede contener "TODO" ni "..." usados
    como relleno (se permiten el spread de JS/TS y `tuple[X, ...]` de Python).
  * Restricción de hardware: menciones a ESP32/ESP8266 solo como prohibición explícita.
  * Imágenes referenciadas que existan.
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MANUAL_DIR = Path(__file__).resolve().parent
REPO = MANUAL_DIR.parent
SOURCES = MANUAL_DIR / "src"
OUTPUT = MANUAL_DIR / "MANUAL_CENTRAL_DE_CONFORT.md"
INCLUDE = re.compile(r"^\{\{include:(?P<path>[^|}]+)\|(?P<lang>[a-z]+)\}\}$", re.M)
CODE_BLOCK = re.compile(r"^```(?P<lang>[a-z]*)\n(?P<body>.*?)^```", re.M | re.S)

# Usos legítimos de "..." que NO son código truncado.
LEGIT_ELLIPSIS = [
    re.compile(r"\.\.\.[A-Za-z_(\[{]"),          # spread / rest de JS-TS: ...rule, ...(x), ...[a]
    re.compile(r"tuple\[[^\]]*, \.\.\.\]"),        # tuple[int, ...] en tipos de Python
]


def render_include(match: re.Match[str]) -> str:
    relative = match.group("path").strip()
    language = match.group("lang")
    source = REPO / relative
    if not source.is_file():
        raise SystemExit(f"[build] No existe el archivo incluido: {relative}")
    content = source.read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n")
    fence = "````" if "```" in content else "```"
    return f"**`{relative}`**\n\n{fence}{language}\n{content}\n{fence}"


def build() -> str:
    parts = [path.read_text(encoding="utf-8") for path in sorted(SOURCES.glob("*.md"))]
    return INCLUDE.sub(render_include, "\n".join(parts))


def audit(document: str) -> list[str]:
    problems: list[str] = []
    for block in CODE_BLOCK.finditer(document):
        language, body = block.group("lang"), block.group("body")
        if language in {"text", "mermaid", ""}:
            continue
        for number, line in enumerate(body.splitlines(), start=1):
            if re.search(r"\bTODO\b", line):
                problems.append(f"TODO en bloque {language}: {line.strip()[:80]}")
            if "..." in line:
                cleaned = line
                for pattern in LEGIT_ELLIPSIS:
                    cleaned = pattern.sub("", cleaned)
                cleaned = re.sub(r'"[^"]*\.\.\.[^"]*"', "", cleaned)  # textos de UI/logs entre comillas
                if "..." in cleaned:
                    problems.append(f"'...' sospechoso en bloque {language} (línea {number}): {line.strip()[:90]}")
    for match in re.finditer(r"[^\n]*\bESP(32|8266)\b[^\n]*", document):
        line = match.group(0)
        if not re.search(r"prohib|no se usa|sin wi-fi|ninguna placa|0 menciones|excluid", line, re.I):
            problems.append(f"Mención a ESP sin contexto de prohibición: {line.strip()[:90]}")
    for image in re.findall(r"!\[[^\]]*\]\(([^)]+)\)", document):
        if not (MANUAL_DIR / image).is_file():
            problems.append(f"Imagen inexistente: {image}")
    return problems


def check_mermaid(document: str, mmdc: list[str]) -> list[str]:
    diagrams = re.findall(r"^```mermaid\n(.*?)^```", document, re.M | re.S)
    errors: list[str] = []
    with tempfile.TemporaryDirectory() as temp:
        for index, diagram in enumerate(diagrams, start=1):
            source = Path(temp) / f"d{index}.mmd"
            source.write_text(diagram, encoding="utf-8")
            result = subprocess.run(
                [*mmdc, "-i", str(source), "-o", str(Path(temp) / f"d{index}.svg")],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
            )
            if result.returncode != 0 or not (Path(temp) / f"d{index}.svg").exists():
                first_line = diagram.strip().splitlines()[0]
                detail = (result.stderr or result.stdout).strip().splitlines()
                errors.append(f"Mermaid #{index} ({first_line}): {detail[-1] if detail else 'sin salida'}")
    print(f"[build] Diagramas Mermaid verificados: {len(diagrams)}, con error: {len(errors)}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check-mermaid", action="store_true")
    parser.add_argument("--mmdc", default="", help="Comando de mermaid-cli (por defecto: 'mmdc' en el PATH)")
    args = parser.parse_args()

    document = build()
    problems = audit(document)
    if args.check_mermaid:
        mmdc = args.mmdc.split("|") if args.mmdc else [shutil.which("mmdc") or "mmdc"]
        problems += check_mermaid(document, mmdc)

    OUTPUT.write_text(document, encoding="utf-8")
    lines = document.count("\n")
    print(f"[build] {OUTPUT.relative_to(REPO)} generado ({lines} líneas, {len(document) / 1024:.0f} KB)")
    if problems:
        print("[build] Problemas encontrados:")
        for problem in problems:
            print("   -", problem)
        return 1
    print("[build] Auditoría OK: sin código truncado, sin ESP32/ESP8266 como solución, imágenes presentes.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
