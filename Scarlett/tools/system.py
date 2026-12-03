"""system.py: the time, and how the PC is doing (memory, disk, processor)."""
import os, sys, time, shutil, platform, ctypes
from router import tool

def memory_gb():
    """(total, free) system memory in GB"""
    if sys.platform == "win32":
        class MS(ctypes.Structure):
            _fields_ = [("len", ctypes.c_ulong), ("load", ctypes.c_ulong), ("total", ctypes.c_ulonglong), ("free", ctypes.c_ulonglong),
                        ("tp", ctypes.c_ulonglong), ("ap", ctypes.c_ulonglong), ("tv", ctypes.c_ulonglong), ("av", ctypes.c_ulonglong),
                        ("ae", ctypes.c_ulonglong)]
        m = MS(); m.len = ctypes.sizeof(MS); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        return m.total / 2**30, m.free / 2**30
    try:
        info = dict(l.split(":", 1) for l in open("/proc/meminfo"))
        kb = lambda k: int(info[k].split()[0]) / 2**20
        return kb("MemTotal"), kb("MemAvailable")
    except Exception: return 0.0, 0.0

@tool("get_time", "The current date and time.")
def get_time(): return time.strftime("It's %H:%M on %A %d %B %Y.")

@tool("system_status", "How the PC is doing: memory in use, free disk space, processor.")
def system_status():
    total, free = memory_gb()
    drive = os.path.splitdrive(os.path.expanduser("~"))[0] + os.sep if sys.platform == "win32" else "/"
    d = shutil.disk_usage(drive)
    return (f"{platform.system()} {platform.release()}, {platform.processor() or platform.machine()}, {os.cpu_count()} threads.\n"
            f"Memory: {total - free:.1f} of {total:.1f} GB in use ({free:.1f} GB free).\n"
            f"Disk {drive}: {d.free / 2**30:.0f} GB free of {d.total / 2**30:.0f} GB.")
