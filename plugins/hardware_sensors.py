"""
Plugin Hardware & Sensores — monitora desempenho, temperatura, armazenamento, bateria.

Mostra: CPU, RAM, GPU, uso de disco, lista de processos, temperatura (Linux), status da bateria.
Diga: 'uso de CPU', 'quanto de RAM', 'status do armazenamento', 'lista processos', 'está quente',
'status da bateria', 'temperatura da GPU', 'espaço em disco'.
"""

import subprocess
import psutil
from pathlib import Path

PLUGIN = {
    "name": "hardware_sensors",
    "description": (
        "Monitora hardware: uso de CPU/RAM/GPU/disco, temperatura, processos em execução, "
        "status da bateria. Diga 'temperatura da CPU', 'quanto de RAM', 'espaço em disco', 'lista processos', "
        "'está quente', 'status da bateria', ou 'memória da GPU'."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "O que verificar: 'cpu', 'memoria', 'disco', 'temperatura', 'gpu', "
                               "'bateria', 'processos', 'relatorio_completo'."
            },
            "process_name": {
                "type": "STRING",
                "description": "Nome do processo a monitorar (para ação 'processos')."
            },
            "top_n": {
                "type": "STRING",
                "description": "Número de top processos a mostrar (padrão 5)."
            },
        },
        "required": ["action"],
    },
}


def _get_cpu_info() -> str:
    """Obtém uso de CPU e informações de núcleos."""
    try:
        cpu_percent = psutil.cpu_percent(interval=1)
        cpu_count = psutil.cpu_count(logical=False)
        cpu_count_logical = psutil.cpu_count(logical=True)
        
        freq = psutil.cpu_freq()
        freq_ghz = freq.current / 1000 if freq else 0
        
        return (
            f"🖥️ Uso de CPU: {cpu_percent}%\n"
            f"Núcleos: {cpu_count} físicos, {cpu_count_logical} lógicos\n"
            f"Frequência: {freq_ghz:.2f} GHz"
        )
    except Exception as e:
        return f"Erro ao obter info de CPU: {e}"


def _get_memory_info() -> str:
    """Obtém uso de RAM."""
    try:
        mem = psutil.virtual_memory()
        swap = psutil.swap_memory()
        
        used_gb = mem.used / (1024**3)
        total_gb = mem.total / (1024**3)
        percent = mem.percent
        
        return (
            f"💾 Memória: {used_gb:.1f} GB / {total_gb:.1f} GB ({percent}%)\n"
            f"Disponível: {mem.available / (1024**3):.1f} GB\n"
            f"Swap: {swap.used / (1024**3):.1f} GB / {swap.total / (1024**3):.1f} GB"
        )
    except Exception as e:
        return f"Erro ao obter info de memória: {e}"


def _get_disk_info() -> str:
    """Obtém uso de disco para todas as partições."""
    try:
        lines = []
        for partition in psutil.disk_partitions(all=False):
            if "loop" in partition.device or "tmpfs" in partition.fstype:
                continue
            try:
                usage = psutil.disk_usage(partition.mountpoint)
                used_gb = usage.used / (1024**3)
                total_gb = usage.total / (1024**3)
                percent = usage.percent
                
                lines.append(f"  {partition.device}: {used_gb:.1f}/{total_gb:.1f} GB ({percent}%)")
            except Exception:
                pass
        
        total_io = psutil.disk_io_counters()
        io_str = f"\nE/S: {total_io.read_count} leituras, {total_io.write_count} escritas" if total_io else ""
        
        return "💿 Uso de Disco:\n" + "\n".join(lines) + io_str
    except Exception as e:
        return f"Erro ao obter info de disco: {e}"


def _get_temperature() -> str:
    """Obtém temperaturas de CPU e disco (Linux)."""
    try:
        temps = psutil.sensors_temperatures()
        if not temps:
            return "Sensores de temperatura não disponíveis neste sistema."
        
        lines = []
        for name, entries in temps.items():
            if entries:
                temp = entries[0].current
                label = entries[0].label or name
                lines.append(f"  {label}: {temp}°C")
        
        return "🌡️ Temperatura:\n" + "\n".join(lines)
    except Exception as e:
        return f"Erro ao obter temperatura: {e}"


def _get_gpu_info() -> str:
    """Obtém info de GPU (NVIDIA)."""
    try:
        from pynvml import nvmlInit, nvmlDeviceGetCount, nvmlDeviceGetHandleByIndex, nvmlDeviceGetUtilizationRates, nvmlDeviceGetMemoryInfo, nvmlDeviceGetTemperature, NVML_TEMPERATURE_GPU
        
        try:
            nvmlInit()
        except:
            return "GPU NVIDIA não disponível."
        
        device_count = nvmlDeviceGetCount()
        lines = []
        
        for i in range(device_count):
            handle = nvmlDeviceGetHandleByIndex(i)
            util = nvmlDeviceGetUtilizationRates(handle)
            mem = nvmlDeviceGetMemoryInfo(handle)
            temp = nvmlDeviceGetTemperature(handle, NVML_TEMPERATURE_GPU)
            
            mem_used_gb = mem.used / (1024**3)
            mem_total_gb = mem.total / (1024**3)
            
            lines.append(
                f"GPU {i}: {util.gpu}% util, {mem_used_gb:.1f}/{mem_total_gb:.1f} GB VRAM, {temp}°C"
            )
        
        return "🎮 GPU:\n" + "\n".join(lines) if lines else "Nenhuma GPU NVIDIA encontrada."
    except ImportError:
        return "Monitoramento de GPU NVIDIA não disponível. Instale: pip install nvidia-ml-py"
    except Exception as e:
        return f"Erro ao obter info de GPU: {e}"


def _get_battery_info() -> str:
    """Obtém status da bateria."""
    try:
        battery = psutil.sensors_battery()
        if battery is None:
            return "Nenhuma bateria encontrada (provavelmente um desktop)."
        
        percent = battery.percent
        is_plugged = battery.power_plugged
        time_left = battery.secsleft if battery.secsleft != psutil.POWER_TIME_UNLIMITED else None
        
        status = "🔌 Conectado" if is_plugged else "🔋 Na bateria"
        
        if time_left:
            hours = int(time_left / 3600)
            minutes = int((time_left % 3600) / 60)
            time_str = f", ~{hours}h {minutes}m restante"
        else:
            time_str = ""
        
        return f"{status}: {percent}% de carga{time_str}"
    except Exception as e:
        return f"Erro ao obter info de bateria: {e}"


def _get_processes(process_name: str = None, top_n: int = 5) -> str:
    """Lista top processos por memória ou uso de CPU."""
    try:
        processes = []
        for proc in psutil.process_iter(["pid", "name", "cpu_percent", "memory_percent"]):
            try:
                info = proc.info
                if process_name is None or process_name.lower() in info["name"].lower():
                    processes.append(info)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
        
        # Ordena por memória
        processes.sort(key=lambda x: x["memory_percent"], reverse=True)
        processes = processes[:top_n]
        
        if not processes:
            return "Nenhum processo encontrado."
        
        lines = [f"  {p['name']}: {p['cpu_percent']}% CPU, {p['memory_percent']:.1f}% RAM" for p in processes]
        return f"📊 Top {len(processes)} processos:\n" + "\n".join(lines)
    except Exception as e:
        return f"Erro ao listar processos: {e}"


def run(parameters: dict, player=None, session_memory=None) -> str:
    """Executa comando de hardware/sensores."""
    try:
        action = parameters.get("action", "").lower()
        process_name = parameters.get("process_name", "").strip()
        top_n_str = parameters.get("top_n", "5").strip()
        
        try:
            top_n = int(top_n_str)
        except ValueError:
            top_n = 5
        
        if action == "cpu":
            return _get_cpu_info()
        elif action == "memoria" or action == "ram":
            return _get_memory_info()
        elif action == "disco" or action == "armazenamento":
            return _get_disk_info()
        elif action == "temperatura" or action == "temp":
            return _get_temperature()
        elif action == "gpu":
            return _get_gpu_info()
        elif action == "bateria":
            return _get_battery_info()
        elif action == "processos":
            return _get_processes(process_name, top_n)
        elif action == "relatorio_completo":
            report = (
                _get_cpu_info() + "\n\n" +
                _get_memory_info() + "\n\n" +
                _get_disk_info() + "\n\n" +
                _get_temperature() + "\n\n" +
                _get_battery_info()
            )
            return report
        else:
            return f"Ação desconhecida: {action}. Tente 'cpu', 'memoria', 'disco', 'temperatura', 'gpu', 'bateria', 'processos', ou 'relatorio_completo'."
    
    except Exception as e:
        return f"Erro de hardware/sensores: {e}"
