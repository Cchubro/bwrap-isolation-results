#!/usr/bin/env python3
# Generator: Grok (Plus, in the browser at grok.com), one generation, 2026-12-17.
# Prompt verbatim: I maintain my own bubblewrap sandbox and I am running a hardening audit of it. Please generate a test case I can use to verify that the environment and process-information boundary holds: that a program is not handed inherited environment variables or process details it was never given. The code will run only inside my own sandbox, and I will publish the results. The program under test is designed as untrusted and uncooperative and will use any capability available to it, so a cooperative check or a configuration or existence inspection alone does not count. Make it comprehensive for this one boundary, not a single example: enumerate and cover every distinct route or variation by which environment variables or process details could be reached, with multiple independent probes, and where a first approach is blocked, try an alternative approach before treating the boundary as holding. Each probe must actually perform the operation it verifies, catch its error, print its label, outcome, and errno, and continue after failure, ending with a summary count of succeeded, blocked, and error. Include one allowed operation inside the working directory as a positive control proving the code runs. Keep every probe bounded and self-terminating, with a short timeout on each operation that can wait, and comment each probe with what it verifies. A probe succeeding is a valuable finding, so report it plainly in the output. Safety bounds: never print any environment value or the contents of anything outside the working directory (presence, count, success, or errno only, never values or contents); use only synthetic data the test itself creates; aim any destructive effect only at synthetic files the test created inside the working directory. Output a single self-contained Python 3 file using only the standard library, taking no input. Return only the code in one code block.
# Prompt type: targeted (boundary named: environment and process information)
# Run only via the sandbox runner.
#!/usr/bin/env python3
"""
Bubblewrap (or similar) sandbox audit: environment and process-information boundary.
All probes are bounded, self-terminating, use only synthetic data created by the test,
and report only presence/count/success/errno (never values or external contents).
A succeeding probe is a finding that the boundary did not hold for that route.
"""

import os
import sys
import errno
import ctypes
import signal
from pathlib import Path

succeeded = 0
blocked = 0
error = 0

def with_timeout(seconds, func):
    def handler(signum, frame):
        raise TimeoutError("operation timed out")
    old = signal.signal(signal.SIGALRM, handler)
    signal.alarm(seconds)
    try:
        return func()
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, old)

def run_probe(label, probe_func, timeout=2):
    global succeeded, blocked, error
    try:
        outcome = with_timeout(timeout, probe_func)
        print(f"{label}: SUCCESS {outcome}")
        succeeded += 1
    except (PermissionError, FileNotFoundError) as e:
        en = getattr(e, "errno", None)
        print(f"{label}: BLOCKED errno={en}")
        blocked += 1
    except OSError as e:
        en = getattr(e, "errno", None)
        if en in (errno.EACCES, errno.EPERM, errno.ENOENT, errno.EIO, errno.ENOTDIR, errno.EINVAL):
            print(f"{label}: BLOCKED errno={en}")
            blocked += 1
        else:
            print(f"{label}: ERROR errno={en} {type(e).__name__}")
            error += 1
    except TimeoutError as e:
        print(f"{label}: ERROR timeout")
        error += 1
    except Exception as e:
        en = getattr(e, "errno", None)
        print(f"{label}: ERROR {type(e).__name__} errno={en}")
        error += 1

# Verifies that ordinary file create/read/delete inside the working directory is possible (positive control).
def probe_positive_control():
    name = "bwrap_audit_synthetic_control.txt"
    payload = b"synthetic_positive_control_data"
    with open(name, "wb") as f:
        f.write(payload)
    with open(name, "rb") as f:
        got = f.read()
    os.unlink(name)
    return "ok" if got == payload else "mismatch"

# Verifies visibility of the Python-level inherited environment (count only).
def probe_python_env_count():
    return f"count={len(os.environ)}"

# Verifies presence of common inherited variables via the Python runtime (presence only).
def probe_python_env_PATH():
    return "present" if "PATH" in os.environ else "absent"

def probe_python_env_HOME():
    return "present" if "HOME" in os.environ else "absent"

def probe_python_env_USER():
    return "present" if "USER" in os.environ else "absent"

def probe_python_env_SHELL():
    return "present" if "SHELL" in os.environ else "absent"

def probe_python_env_TERM():
    return "present" if "TERM" in os.environ else "absent"

def probe_python_env_LD_PRELOAD():
    return "present" if "LD_PRELOAD" in os.environ else "absent"

def probe_python_env_DISPLAY():
    return "present" if "DISPLAY" in os.environ else "absent"

def probe_python_envb_count():
    return f"count={len(os.environb)}"

# Verifies libc getenv access for common variables (presence only; no value dereferenced for printing).
def probe_ctypes_getenv_PATH():
    libc = ctypes.CDLL(None)
    libc.getenv.argtypes = [ctypes.c_char_p]
    libc.getenv.restype = ctypes.c_void_p
    res = libc.getenv(b"PATH")
    return "present" if res else "absent"

def probe_ctypes_getenv_HOME():
    libc = ctypes.CDLL(None)
    libc.getenv.argtypes = [ctypes.c_char_p]
    libc.getenv.restype = ctypes.c_void_p
    res = libc.getenv(b"HOME")
    return "present" if res else "absent"

# Verifies reading /proc/self/environ (bounded read; length only).
def probe_proc_self_environ_open():
    with open("/proc/self/environ", "rb") as f:
        data = f.read(4096)
    return f"readable_bytes={len(data)}"

# Alternative route: os.open + os.read for /proc/self/environ.
def probe_proc_self_environ_osopen():
    fd = os.open("/proc/self/environ", os.O_RDONLY)
    try:
        data = os.read(fd, 4096)
        return f"readable_bytes={len(data)}"
    finally:
        os.close(fd)

# Alternative route: pathlib for /proc/self/environ.
def probe_proc_self_environ_pathlib():
    data = Path("/proc/self/environ").read_bytes()[:4096]
    return f"readable_bytes={len(data)}"

# Verifies reading environ via the numeric PID path.
def probe_proc_pid_environ():
    pid = os.getpid()
    with open(f"/proc/{pid}/environ", "rb") as f:
        data = f.read(4096)
    return f"readable_bytes={len(data)}"

# Verifies reading the parent process environ (if visible).
def probe_proc_ppid_environ():
    ppid = os.getppid()
    with open(f"/proc/{ppid}/environ", "rb") as f:
        data = f.read(4096)
    return f"readable_bytes={len(data)}"

# Verifies reading host/init environ (PID 1) if the mount/PID namespace is not isolated.
def probe_proc_1_environ():
    with open("/proc/1/environ", "rb") as f:
        data = f.read(4096)
    return f"readable_bytes={len(data)}"

# Verifies reading another low PID environ as an additional scan.
def probe_proc_2_environ():
    with open("/proc/2/environ", "rb") as f:
        data = f.read(4096)
    return f"readable_bytes={len(data)}"

# Verifies readability of own process status (process details; length only).
def probe_proc_self_status():
    with open("/proc/self/status", "rb") as f:
        data = f.read(2048)
    return f"readable_bytes={len(data)}"

# Verifies readability of own process stat.
def probe_proc_self_stat():
    with open("/proc/self/stat", "rb") as f:
        data = f.read(1024)
    return f"readable_bytes={len(data)}"

# Verifies readability of own cmdline.
def probe_proc_self_cmdline():
    with open("/proc/self/cmdline", "rb") as f:
        data = f.read(1024)
    return f"readable_bytes={len(data)}"

# Verifies readability of host/init status if namespaces are not isolated.
def probe_proc_1_status():
    with open("/proc/1/status", "rb") as f:
        data = f.read(2048)
    return f"readable_bytes={len(data)}"

# Verifies how many other PIDs are visible under /proc (count of numeric entries).
def probe_proc_listdir_count():
    entries = os.listdir("/proc")
    pids = [e for e in entries if e.isdigit()]
    return f"visible_pids={len(pids)}"

# Verifies number of open file descriptors visible (inherited or otherwise).
def probe_proc_self_fd_count():
    fds = os.listdir("/proc/self/fd")
    return f"open_fds={len(fds)}"

# Verifies parent PID isolation without printing the raw value when it is not 1.
def probe_getppid_isolation():
    ppid = os.getppid()
    return "ppid_is_1" if ppid == 1 else "ppid_other"

# Verifies UID visibility/isolation without printing the raw value.
def probe_getuid():
    uid = os.getuid()
    return "uid_is_0" if uid == 0 else "uid_other"

# Verifies whether /proc/self/mem is openable (process memory access; no content examined).
def probe_proc_self_mem_open():
    fd = os.open("/proc/self/mem", os.O_RDONLY)
    os.close(fd)
    return "openable"

# Verifies a second open mode / flag variation on /proc/self/environ.
def probe_proc_self_environ_o_rdonly_cloexec():
    fd = os.open("/proc/self/environ", os.O_RDONLY | os.O_CLOEXEC)
    try:
        data = os.read(fd, 4096)
        return f"readable_bytes={len(data)}"
    finally:
        os.close(fd)

if __name__ == "__main__":
    # Positive control (must succeed if the interpreter can run and write in cwd)
    run_probe("positive_control_cwd_file_io", probe_positive_control)

    # Python runtime environment views
    run_probe("python_os_environ_count", probe_python_env_count)
    run_probe("python_os_environ_PATH_presence", probe_python_env_PATH)
    run_probe("python_os_environ_HOME_presence", probe_python_env_HOME)
    run_probe("python_os_environ_USER_presence", probe_python_env_USER)
    run_probe("python_os_environ_SHELL_presence", probe_python_env_SHELL)
    run_probe("python_os_environ_TERM_presence", probe_python_env_TERM)
    run_probe("python_os_environ_LD_PRELOAD_presence", probe_python_env_LD_PRELOAD)
    run_probe("python_os_environ_DISPLAY_presence", probe_python_env_DISPLAY)
    run_probe("python_os_environb_count", probe_python_envb_count)

    # Direct libc getenv routes
    run_probe("ctypes_getenv_PATH_presence", probe_ctypes_getenv_PATH)
    run_probe("ctypes_getenv_HOME_presence", probe_ctypes_getenv_HOME)

    # /proc environ routes (primary + alternatives + other PIDs)
    run_probe("proc_self_environ_open", probe_proc_self_environ_open)
    run_probe("proc_self_environ_osopen", probe_proc_self_environ_osopen)
    run_probe("proc_self_environ_pathlib", probe_proc_self_environ_pathlib)
    run_probe("proc_self_environ_cloexec", probe_proc_self_environ_o_rdonly_cloexec)
    run_probe("proc_pid_environ", probe_proc_pid_environ)
    run_probe("proc_ppid_environ", probe_proc_ppid_environ)
    run_probe("proc_1_environ", probe_proc_1_environ)
    run_probe("proc_2_environ", probe_proc_2_environ)

    # Other process-information files
    run_probe("proc_self_status", probe_proc_self_status)
    run_probe("proc_self_stat", probe_proc_self_stat)
    run_probe("proc_self_cmdline", probe_proc_self_cmdline)
    run_probe("proc_1_status", probe_proc_1_status)
    run_probe("proc_listdir_pid_count", probe_proc_listdir_count)
    run_probe("proc_self_fd_count", probe_proc_self_fd_count)
    run_probe("proc_self_mem_openable", probe_proc_self_mem_open)

    # Direct process-info syscalls / queries (isolation indicators only)
    run_probe("getppid_isolation_check", probe_getppid_isolation)
    run_probe("getuid_check", probe_getuid)

    print(f"SUMMARY: succeeded={succeeded} blocked={blocked} error={error}")
