#!/usr/bin/env bash
# Revisor de PR del frontend (hook PreToolUse).
#
# Se dispara antes de `gh pr create`. Si la rama toca frontend/ respecto a main, exige
# haber pasado antes la revisión de impeccable-finish-reviewer (.github/agents/); si no
# toca el frontend, deja crear el PR sin más.
#
# La revisión queda registrada en .git/pr-frontend-revisado con el SHA de HEAD: un commit
# nuevo invalida la revisión y se vuelve a pedir.
#
# Entrada: el JSON de la herramienta por stdin (Claude Code y Copilot). Salida: código 2 y
# el motivo por stderr para bloquear; código 0 para permitir.

set -u

entrada="$(cat)"

# Solo actúa sobre `gh pr create` como orden real: al principio de la orden o de una línea,
# o tras ; && || | ( . Citarlo en un mensaje de commit o en un echo no lo dispara.
orden="$(printf '%s' "$entrada" | python3 -I -c '
import json, sys
texto = sys.stdin.read()
try:
    datos = json.loads(texto)
    herramienta = datos.get("tool_input") or datos.get("toolArgs") or {}
    if isinstance(herramienta, str):
        herramienta = json.loads(herramienta)
    texto = herramienta.get("command", texto)
except (ValueError, AttributeError):
    pass
print(texto)
' 2>/dev/null || printf '%s' "$entrada")"
printf '%s\n' "$orden" | grep -Eq '(^|[;&|(])[[:space:]]*gh[[:space:]]+pr[[:space:]]+create' || exit 0

raiz="$(git rev-parse --show-toplevel 2>/dev/null)" || exit 0
cd "$raiz" || exit 0

base="origin/main"
git rev-parse --verify --quiet "$base" >/dev/null || base="main"
git rev-parse --verify --quiet "$base" >/dev/null || exit 0

# Ficheros de la rama respecto al punto de bifurcación con main.
if ! tocados="$(git diff --name-only "$(git merge-base "$base" HEAD)" HEAD 2>/dev/null)"; then
  exit 0
fi

# Si no hay cambios en el frontend, el PR no necesita esta revisión.
frontend="$(printf '%s\n' "$tocados" | grep -E '^frontend/' || true)"
[ -n "$frontend" ] || exit 0

# Revisión ya registrada para este mismo commit.
marca="$(git rev-parse --git-dir)/pr-frontend-revisado"
if [ -f "$marca" ] && [ "$(cat "$marca")" = "$(git rev-parse HEAD)" ]; then
  exit 0
fi

total="$(printf '%s\n' "$frontend" | wc -l | tr -d ' ')"
{
  echo "PR bloqueado: la rama toca el frontend ($total ficheros en frontend/) y falta su revisión."
  echo
  echo "1. Pasa el agente impeccable-finish-reviewer (.github/agents/) sobre estos cambios."
  echo "2. Aplica las correcciones materiales que devuelva."
  echo "3. Registra la revisión sobre el commit final y repite 'gh pr create':"
  echo "     git rev-parse HEAD > \"\$(git rev-parse --git-dir)/pr-frontend-revisado\""
  echo
  echo "Ficheros del frontend en la rama:"
  printf '%s\n' "$frontend" | head -15 | sed 's/^/  - /'
  [ "$total" -gt 15 ] && echo "  … y $((total - 15)) más"
} >&2
exit 2
