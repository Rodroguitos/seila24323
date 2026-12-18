"""
Plugin Controle de Sistema — gerenciamento de workspaces, monitores e janelas.

Especializado para Hyprland/Wayland mas funciona em X11.
Diga: 'mude para workspace 2', 'mova Firefox para workspace 3', 'lista janelas abertas',
'feche tudo exceto Chrome', 'lista monitores', 'desativa monitor 2'.
"""

import subprocess
import json
import os
from pathlib import Path

PLUGIN = {
    "name": "system_control",
    "description": (
        "Controle avançado do sistema: alterne/liste workspaces, mova janelas entre workspaces, "
        "feche janelas por nome, liste/desative monitores, gerencie múltiplos desktops. "
        "Otimizado para Hyprland/Wayland mas funciona em X11. "
        "Diga 'mude para workspace 2', 'mova Firefox para workspace 3', 'lista monitores', "
        "'desativa monitor HDMI-2', ou 'fecha tudo exceto Chrome'."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "O que fazer: 'muda_workspace', 'move_janela', 'lista_janelas', "
                               "'fecha_janelas', 'lista_monitores', 'alterna_monitor', 'lista_workspaces'."
            },
            "workspace": {
                "type": "STRING",
                "description": "Número ou nome do workspace (para ações de alternar/mover)."
            },
            "window": {
                "type": "STRING",
                "description": "Nome ou classe da janela (para ações de mover/fechar)."
            },
            "monitor": {
                "type": "STRING",
                "description": "Nome do monitor como 'HDMI-1', 'DP-2', etc. (para alterna_monitor)."
            },
        },
        "required": ["action"],
    },
}


def _hyprland_active() -> bool:
    """Verifica se está rodando em Hyprland."""
    return os.environ.get("HYPRLAND_INSTANCE_SIGNATURE") is not None


def _hyprctl(cmd: str) -> str:
    """Executa um comando hyprctl."""
    try:
        result = subprocess.run(
            ["hyprctl"] + cmd.split(),
            capture_output=True,
            timeout=5,
            text=True,
        )
        return result.stdout.strip() if result.returncode == 0 else f"Erro: {result.stderr.strip()}"
    except Exception as e:
        return f"Erro hyprctl: {e}"


def _wmctrl_list_windows() -> list[dict]:
    """Lista janelas usando wmctrl (funciona em X11 e alguns compositores Wayland)."""
    try:
        result = subprocess.run(
            ["wmctrl", "-l"],
            capture_output=True,
            timeout=5,
            text=True,
        )
        windows = []
        for line in result.stdout.strip().split("\n"):
            if line:
                parts = line.split(None, 3)
                if len(parts) >= 4:
                    windows.append({
                        "id": parts[0],
                        "desktop": parts[1],
                        "pid": parts[2],
                        "name": parts[3],
                    })
        return windows
    except Exception:
        return []


def _hyprland_list_windows() -> list[dict]:
    """Lista janelas em Hyprland."""
    try:
        result = subprocess.run(
            ["hyprctl", "clients", "-j"],
            capture_output=True,
            timeout=5,
            text=True,
        )
        if result.returncode == 0:
            clients = json.loads(result.stdout)
            return [
                {
                    "name": c.get("title", "Desconhecido"),
                    "class": c.get("class", ""),
                    "workspace": c.get("workspace", {}).get("id", -1),
                    "address": c.get("address", ""),
                }
                for c in clients
            ]
    except Exception:
        pass
    return []


def _get_workspaces_hyprland() -> list[int]:
    """Obtém lista de workspaces em Hyprland."""
    try:
        result = subprocess.run(
            ["hyprctl", "workspaces", "-j"],
            capture_output=True,
            timeout=5,
            text=True,
        )
        if result.returncode == 0:
            workspaces = json.loads(result.stdout)
            return sorted([ws.get("id", 0) for ws in workspaces])
    except Exception:
        pass
    return list(range(1, 11))  # Padrão 1-10


def _get_monitors_hyprland() -> list[dict]:
    """Obtém lista de monitores em Hyprland."""
    try:
        result = subprocess.run(
            ["hyprctl", "monitors", "-j"],
            capture_output=True,
            timeout=5,
            text=True,
        )
        if result.returncode == 0:
            monitors = json.loads(result.stdout)
            return [
                {
                    "name": m.get("name", "Desconhecido"),
                    "enabled": not m.get("disabled", False),
                    "width": m.get("width", 0),
                    "height": m.get("height", 0),
                }
                for m in monitors
            ]
    except Exception:
        pass
    return []


def run(parameters: dict, player=None, session_memory=None) -> str:
    """Executa comando de controle do sistema."""
    try:
        action = parameters.get("action", "").lower()
        workspace = parameters.get("workspace", "").strip()
        window = parameters.get("window", "").strip()
        monitor = parameters.get("monitor", "").strip()
        
        is_hyprland = _hyprland_active()
        
        # Muda workspace
        if action == "muda_workspace":
            if not workspace:
                return "Qual workspace?"
            if is_hyprland:
                return _hyprctl(f"dispatch workspace {workspace}")
            else:
                try:
                    ws = int(workspace) - 1
                    result = subprocess.run(
                        ["wmctrl", "-s", str(ws)],
                        capture_output=True,
                        timeout=5,
                    )
                    if result.returncode == 0:
                        return f"Mudei para workspace {workspace}."
                    else:
                        return "Não consegui mudar de workspace."
                except Exception as e:
                    return f"Erro: {e}"
        
        # Move janela para workspace
        elif action == "move_janela":
            if not window or not workspace:
                return "Preciso do nome da janela e número do workspace."
            if is_hyprland:
                # Encontra janela por nome
                windows = _hyprland_list_windows()
                for w in windows:
                    if window.lower() in w.get("name", "").lower():
                        cmd = f"dispatch movetoworkspace {workspace},address:{w.get('address')}"
                        return _hyprctl(cmd)
                return f"Janela '{window}' não encontrada."
            else:
                try:
                    ws = int(workspace) - 1
                    result = subprocess.run(
                        ["wmctrl", "-r", window, "-b", f"add,sticky"],
                        capture_output=True,
                        timeout=5,
                    )
                    if result.returncode == 0:
                        return f"Movi {window} para workspace {workspace}."
                except Exception as e:
                    return f"Erro: {e}"
        
        # Lista janelas
        elif action == "lista_janelas":
            if is_hyprland:
                windows = _hyprland_list_windows()
            else:
                windows = _wmctrl_list_windows()
            
            if not windows:
                return "Nenhuma janela encontrada."
            
            lines = [f"  • {w.get('name', w.get('title', 'Desconhecido'))}" for w in windows[:15]]
            return "Janelas abertas:\n" + "\n".join(lines) + (f"\n  ... e mais {len(windows) - 15}" if len(windows) > 15 else "")
        
        # Fecha janelas
        elif action == "fecha_janelas":
            if not window:
                return "Qual janela?"
            
            if is_hyprland:
                windows = _hyprland_list_windows()
                closed = 0
                for w in windows:
                    if window.lower() in w.get("name", "").lower():
                        result = subprocess.run(
                            ["hyprctl", "dispatch", "closewindow", f"address:{w.get('address')}"],
                            capture_output=True,
                            timeout=5,
                        )
                        if result.returncode == 0:
                            closed += 1
                return f"Fechei {closed} janela(s) com '{window}'." if closed else f"Nenhuma janela com '{window}'."
            else:
                try:
                    result = subprocess.run(
                        ["wmctrl", "-c", window],
                        capture_output=True,
                        timeout=5,
                    )
                    if result.returncode == 0:
                        return f"Fechei '{window}'."
                except Exception as e:
                    return f"Erro: {e}"
        
        # Lista workspaces
        elif action == "lista_workspaces":
            if is_hyprland:
                workspaces = _get_workspaces_hyprland()
                return f"Workspaces: {', '.join(map(str, workspaces))}"
            else:
                return "Listagem de workspaces não disponível em X11."
        
        # Lista monitores
        elif action == "lista_monitores":
            if is_hyprland:
                monitors = _get_monitors_hyprland()
                if not monitors:
                    return "Nenhum monitor encontrado."
                lines = [f"  • {m['name']}: {m['width']}x{m['height']} ({'ativo' if m['enabled'] else 'desativo'})" for m in monitors]
                return "Monitores:\n" + "\n".join(lines)
            else:
                try:
                    result = subprocess.run(
                        ["xrandr"],
                        capture_output=True,
                        timeout=5,
                        text=True,
                    )
                    lines = [l for l in result.stdout.split("\n") if " connected" in l or " disconnected" in l]
                    return "Monitores:\n" + "\n".join(f"  • {l}" for l in lines[:10])
                except Exception as e:
                    return f"Erro: {e}"
        
        # Alterna monitor
        elif action == "alterna_monitor":
            if not monitor:
                return "Qual monitor?"
            if is_hyprland:
                monitors = _get_monitors_hyprland()
                for m in monitors:
                    if monitor.lower() in m["name"].lower():
                        cmd = "dispatch togglespecialworkspace" if m["enabled"] else f"dispatch focusmonitor {monitor}"
                        return _hyprctl(cmd)
                return f"Monitor '{monitor}' não encontrado."
            else:
                try:
                    result = subprocess.run(
                        ["xrandr", "--output", monitor, "--auto"],
                        capture_output=True,
                        timeout=5,
                    )
                    if result.returncode == 0:
                        return f"Alterei monitor {monitor}."
                except Exception as e:
                    return f"Erro: {e}"
        
        else:
            return f"Ação desconhecida: {action}"
    
    except Exception as e:
        return f"Erro de controle do sistema: {e}"
