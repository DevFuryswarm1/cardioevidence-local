"""Perfil de la maquina (Unidad 5): CPU, GPU, NPU, RAM y dispositivos que ve OpenVINO."""
import json
import os
import platform
import shutil
import subprocess

import openvino as ov
import psutil


def nombre_cpu():
    if platform.system() == "Windows":
        try:
            out = subprocess.run(["powershell", "-NoProfile", "-Command",
                                  "(Get-CimInstance Win32_Processor).Name"], capture_output=True, text=True, timeout=20)
            if out.stdout.strip():
                return out.stdout.strip()
        except Exception:
            pass
    return platform.processor() or platform.machine()


def gpus_nvidia():
    if not shutil.which("nvidia-smi"):
        return []
    out = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
                         capture_output=True, text=True)
    return [l.strip() for l in out.stdout.splitlines() if l.strip()]


def main():
    core = ov.Core()
    dispositivos = {d: core.get_property(d, "FULL_DEVICE_NAME") for d in core.available_devices}
    perfil = {
        "sistema": f"{platform.system()} {platform.release()} ({platform.version()})",
        "cpu": nombre_cpu(),
        "nucleos_fisicos": psutil.cpu_count(logical=False),
        "hilos": psutil.cpu_count(logical=True),
        "ram_total_gb": round(psutil.virtual_memory().total / 2**30, 1),
        "ram_disponible_gb": round(psutil.virtual_memory().available / 2**30, 1),
        "disco_libre_gb": round(shutil.disk_usage(os.getcwd()).free / 2**30, 1),
        "gpu_nvidia": gpus_nvidia(),
        "openvino": ov.get_version(),
        "dispositivos_openvino": dispositivos,
        "npu_disponible": "NPU" in dispositivos,
        "python": platform.python_version(),
    }
    print("\n PERFIL DE LA MAQUINA (CardioEvidence Local)\n" + "-" * 60)
    for k, v in perfil.items():
        print(f" {k:<22} {v}")
    os.makedirs("docs", exist_ok=True)
    with open(os.path.join("docs", "perfil_maquina.json"), "w", encoding="utf-8") as f:
        json.dump(perfil, f, ensure_ascii=False, indent=2)
    print("-" * 60 + "\n Guardado en docs/perfil_maquina.json")


if __name__ == "__main__":
    main()
