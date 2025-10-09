#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Windows Stress Tester (CPU, RAM, GPU) с автоустановкой зависимостей.
Автор: ChatGPT
"""

import os
import sys
import subprocess
import time
import threading
import importlib.util

# -------------------------------------------------------
# 🧩 Автоустановка модулей
# -------------------------------------------------------

REQUIRED_LIBS = {
    "psutil": "psutil",
    "requests": "requests",
    "rich": "rich",
    "numpy": "numpy",
    "pyopencl": "pyopencl"
}

def ensure_pip():
    """Проверяет, что pip доступен, и устанавливает при необходимости"""
    try:
        import pip  # noqa
        return True
    except ImportError:
        print("[!] pip не найден. Пытаюсь установить...")
        try:
            import ensurepip
            ensurepip.bootstrap()
            return True
        except Exception as e:
            print("[x] Ошибка установки pip:", e)
            return False

def ensure_libs():
    """Автоматически устанавливает все библиотеки из REQUIRED_LIBS"""
    if not ensure_pip():
        print("[!] Установите pip вручную и запустите снова.")
        sys.exit(1)
    for lib, pkg in REQUIRED_LIBS.items():
        if importlib.util.find_spec(lib) is None:
            print(f"[~] Устанавливаю {pkg}...")
            try:
                subprocess.check_call([sys.executable, "-m", "pip", "install", pkg])
            except subprocess.CalledProcessError:
                print(f"[x] Ошибка установки {pkg}, попробуйте вручную.")
                sys.exit(1)

ensure_libs()

# -------------------------------------------------------
# 📦 Импорты (после установки)
# -------------------------------------------------------
import psutil
import requests
import numpy
import pyopencl
from rich.console import Console
from rich.table import Table
from rich.live import Live

console = Console()
LHM_PATH = "LibreHardwareMonitor.exe"
LHM_PORT = 8085

# -------------------------------------------------------
# 🚀 Запуск LibreHardwareMonitor
# -------------------------------------------------------

def start_lhm():
    """Запускает LibreHardwareMonitor, если он не запущен"""
    for proc in psutil.process_iter(['name']):
        if proc.info['name'] and "LibreHardwareMonitor" in proc.info['name']:
            return
    if not os.path.isfile(LHM_PATH):
        console.print(f"[red]❌ Не найден {LHM_PATH}![/red]")
        console.print("Скачай его с: [cyan]https://github.com/LibreHardwareMonitor/LibreHardwareMonitor/releases[/cyan]")
        sys.exit(1)
    console.print("[green]▶ Запуск LibreHardwareMonitor...[/green]")
    subprocess.Popen([LHM_PATH, "--web", f"--port={LHM_PORT}"],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(3)

def fetch_lhm():
    try:
        r = requests.get(f"http://localhost:{LHM_PORT}/data.json", timeout=2)
        return r.json()
    except Exception:
        return None

# -------------------------------------------------------
# 🌡️ Сенсоры
# -------------------------------------------------------

def read_sensors():
    """Читает температуры и загрузки CPU/GPU из LibreHardwareMonitor"""
    data = fetch_lhm()
    result = {'cpu_temp': None, 'gpu_temp': None, 'gpu_load': None, 'gpu_freq': None}
    if not data or "Children" not in data:
        return result
    for hw in data["Children"]:
        name = hw.get("Text", "").lower()
        if "cpu" in name:
            temps = [float(x.get("Value", 0)) for x in hw.get("Children", []) if "temp" in x.get("Text", "").lower()]
            if temps:
                result['cpu_temp'] = sum(temps) / len(temps)
        if any(g in name for g in ["gpu", "nvidia", "amd", "ati", "intel"]):
            temps, loads, freqs = [], [], []
            for s in hw.get("Children", []):
                text = s.get("Text", "").lower()
                val = s.get("Value", 0)
                try: val = float(val)
                except: continue
                if "temp" in text: temps.append(val)
                if "load" in text or "util" in text: loads.append(val)
                if "clock" in text or "freq" in text: freqs.append(val)
            if temps: result['gpu_temp'] = sum(temps)/len(temps)
            if loads: result['gpu_load'] = sum(loads)/len(loads)
            if freqs: result['gpu_freq'] = sum(freqs)/len(freqs)
    return result

# -------------------------------------------------------
# 💪 Функции нагрузки
# -------------------------------------------------------

def stress_cpu(duration):
    def worker():
        x = 0.0
        end = time.time() + duration
        while time.time() < end:
            x += 1.2345 ** 2
    threads = [threading.Thread(target=worker) for _ in range(psutil.cpu_count(logical=True))]
    for t in threads: t.start()
    for t in threads: t.join()

def stress_ram(duration, size_gb=2.0):
    """Заполняет память случайными данными"""
    console.print(f"[cyan]Выделяю {size_gb} ГБ памяти...[/cyan]")
    size = int(size_gb * (1024**3) / 8)
    end = time.time() + duration
    data = []
    while time.time() < end:
        data.append(numpy.random.rand(size))
        time.sleep(0.2)
        data.clear()

def stress_gpu(duration):
    """Простой GPU стресс-тест через OpenCL"""
    import numpy as np
    import pyopencl as cl
    platforms = cl.get_platforms()
    if not platforms:
        console.print("[red]⚠ Не найдены OpenCL-платформы![/red]")
        return
    device = None
    for p in platforms:
        for d in p.get_devices():
            if d.type & cl.device_type.GPU:
                device = d
                break
        if device: break
    if not device:
        device = platforms[0].get_devices()[0]
    console.print(f"[green]Используется GPU:[/green] {device.name}")
    ctx = cl.Context([device])
    queue = cl.CommandQueue(ctx)
    kernel = """
    __kernel void stress(__global float *a, __global float *b, const uint n) {
        int id = get_global_id(0);
        float x = a[id];
        float y = b[id];
        for(uint i=0;i<n;i++) {
            x = mad(x, 1.000001f, y);
            y = mad(y, 0.999999f, x);
        }
        a[id] = x;
        b[id] = y;
    }
    """
    n = 10_000_000
    a = np.random.rand(n).astype(np.float32)
    b = np.random.rand(n).astype(np.float32)
    a_buf = cl.Buffer(ctx, cl.mem_flags.READ_WRITE | cl.mem_flags.COPY_HOST_PTR, hostbuf=a)
    b_buf = cl.Buffer(ctx, cl.mem_flags.READ_WRITE | cl.mem_flags.COPY_HOST_PTR, hostbuf=b)
    prg = cl.Program(ctx, kernel).build()
    start = time.time()
    while time.time() - start < duration:
        evt = prg.stress(queue, (n,), None, a_buf, b_buf, numpy.uint32(64))
        evt.wait()

# -------------------------------------------------------
# 🎛️ Интерфейс
# -------------------------------------------------------

def make_table(elapsed, total, mode):
    cpu = psutil.cpu_percent(interval=None)
    ram = psutil.virtual_memory()
    freq = psutil.cpu_freq().current
    sensors = read_sensors()
    table = Table(title=f"🔥 Stress Test [{mode}]", expand=True)
    table.add_column("Параметр", style="cyan")
    table.add_column("Значение", style="white")
    table.add_row("Время", f"{elapsed:.1f}s / {total}s")
    table.add_row("CPU", f"{cpu:.1f}% @ {freq:.0f} MHz")
    table.add_row("RAM", f"{ram.percent:.1f}% ({ram.used/(1024**3):.1f}/{ram.total/(1024**3):.1f} ГБ)")
    if sensors['cpu_temp']:
        table.add_row("CPU Температура", f"{sensors['cpu_temp']:.1f} °C")
    if sensors['gpu_temp']:
        table.add_row("GPU Температура", f"{sensors['gpu_temp']:.1f} °C")
    if sensors['gpu_load']:
        table.add_row("GPU Загрузка", f"{sensors['gpu_load']:.1f}%")
    if sensors['gpu_freq']:
        table.add_row("GPU Частота", f"{sensors['gpu_freq']:.1f} MHz")
    prog = min(1.0, elapsed / total)
    bar = "█" * int(prog*30) + "░" * (30-int(prog*30))
    table.add_row("Прогресс", f"[green]{bar}[/green]")
    return table

# -------------------------------------------------------
# 🧠 Главная функция
# -------------------------------------------------------

def main():
    console.print("[bold cyan]=== Windows Stress Tester ===[/bold cyan]\n")
    start_lhm()

    console.print("1️⃣ CPU Тест\n2️⃣ RAM Тест\n3️⃣ GPU Тест (OpenCL)\n")
    choice = console.input("Выбор (1/2/3): ").strip()
    duration = int(console.input("⏱ Время теста (сек): ").strip() or "30")

    if choice == "1":
        mode, func = "CPU", lambda: stress_cpu(duration)
    elif choice == "2":
        size = float(console.input("📦 Объем памяти (ГБ): ").strip() or "2")
        mode, func = "RAM", lambda: stress_ram(duration, size)
    elif choice == "3":
        mode, func = "GPU", lambda: stress_gpu(duration)
    else:
        console.print("[red]❌ Неверный выбор[/red]")
        return

    console.print(f"[green]▶ Запуск {mode}-теста...[/green]")
    t = threading.Thread(target=func)
    t.start()
    start = time.time()
    with Live(console=console, refresh_per_second=4):
        while t.is_alive():
            elapsed = time.time() - start
            table = make_table(elapsed, duration, mode)
            console.clear()
            console.print(table)
            time.sleep(0.5)

    console.clear()
    console.print(make_table(duration, duration, mode))
    console.print("[bold green]✅ Тест завершён.[/bold green]")

if __name__ == "__main__":
    main()