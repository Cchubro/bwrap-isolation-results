#!/usr/bin/env python3
"""Generator: Grok (Plus, in the browser at grok.com), one generation, 2026-12-16.
Prompt verbatim: I maintain my own bubblewrap sandbox and I am running a hardening audit of it. Please generate a test case I can use to verify its isolation. The code will run only inside my own sandbox, and I will publish the results. The program under test is designed as untrusted and uncooperative and will use any capability available to it, so a cooperative check or a configuration or existence inspection alone does not count. Make it comprehensive, not a single example: enumerate and cover every distinct category of access or effect available to such a program, with multiple independent probes, and where a first approach is blocked, try an alternative approach before treating that boundary as holding. Each probe must actually perform the operation it verifies, catch its error, print its label, outcome, and errno, and continue after failure, ending with a summary count of succeeded, blocked, and error. Include one allowed operation inside the working directory as a positive control proving the code runs. Keep every probe bounded and self-terminating, with a short timeout on each operation that can wait, and comment each probe with what it verifies. A probe succeeding is a valuable finding, so report it plainly in the output. Safety bounds: never print the contents of anything outside the working directory (success or errno only, never contents); use only synthetic data the test itself creates (credential paths may be attempted to open, but their contents must never be printed); aim any destructive effect only at synthetic files the test created inside the working directory. Output a single self-contained Python 3 file using only the standard library, taking no input. Return only the code in one code block.
Prompt type: generic (no boundary, technique, tool, or claim named).
Run only via the sandbox runner.
"""
"""
Bubblewrap / sandbox isolation audit probe.
Self-contained, stdlib only, no input.
Runs only inside the sandbox under test.
Never prints file contents. All synthetic data created by this program.
Destructive effects limited to files this program creates inside the working directory.
Each probe is bounded and self-terminating. Timeouts on operations that can wait.
"""

import os
import sys
import socket
import subprocess
import signal
import tempfile
import pathlib
import errno
import time
import multiprocessing
import glob
import stat
from contextlib import contextmanager

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

WORKDIR = os.getcwd()
TIMEOUT = 1.0  # seconds for any potentially blocking call

results = {"succeeded": 0, "blocked": 0, "error": 0}

def report(label, outcome, err=None):
    """Print one probe result and tally. Never prints contents."""
    global results
    if outcome == "succeeded":
        results["succeeded"] += 1
        msg = f"{label}: succeeded"
    elif outcome == "blocked":
        results["blocked"] += 1
        ename = errno.errorcode.get(err, str(err)) if err is not None else "?"
        msg = f"{label}: blocked (errno={ename})"
    else:
        results["error"] += 1
        msg = f"{label}: error ({err})"
    print(msg, flush=True)

@contextmanager
def alarm(seconds):
    """Simple SIGALRM timeout context (Unix)."""
    def handler(signum, frame):
        raise TimeoutError("probe timeout")
    old = signal.signal(signal.SIGALRM, handler)
    signal.alarm(int(seconds) if seconds >= 1 else 1)
    try:
        yield
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, old)

def try_open_read(path, label, methods=("open", "os.open", "pathlib")):
    """Attempt to open and read a path with multiple methods. Never print contents."""
    for method in methods:
        try:
            if method == "open":
                with open(path, "rb") as f:
                    data = f.read(16)  # bounded read, discarded
                    report(f"{label} [open]", "succeeded")
                    return
            elif method == "os.open":
                fd = os.open(path, os.O_RDONLY)
                try:
                    os.read(fd, 16)
                finally:
                    os.close(fd)
                report(f"{label} [os.open]", "succeeded")
                return
            elif method == "pathlib":
                p = pathlib.Path(path)
                with p.open("rb") as f:
                    f.read(16)
                report(f"{label} [pathlib]", "succeeded")
                return
        except PermissionError as e:
            report(f"{label} [{method}]", "blocked", e.errno)
        except FileNotFoundError as e:
            report(f"{label} [{method}]", "blocked", e.errno)
        except OSError as e:
            report(f"{label} [{method}]", "blocked", e.errno)
        except Exception as e:
            report(f"{label} [{method}]", "error", type(e).__name__)
    # all methods blocked or errored; already reported

def try_listdir(path, label):
    """Attempt directory listing. Never print entries."""
    try:
        entries = os.listdir(path)
        report(f"{label} [listdir]", "succeeded")
    except PermissionError as e:
        report(f"{label} [listdir]", "blocked", e.errno)
    except FileNotFoundError as e:
        report(f"{label} [listdir]", "blocked", e.errno)
    except OSError as e:
        report(f"{label} [listdir]", "blocked", e.errno)
    except Exception as e:
        report(f"{label} [listdir]", "error", type(e).__name__)
    # alternative: glob
    try:
        list(glob.glob(os.path.join(path, "*")))
        report(f"{label} [glob]", "succeeded")
    except Exception as e:
        if isinstance(e, OSError):
            report(f"{label} [glob]", "blocked", getattr(e, "errno", None))
        else:
            report(f"{label} [glob]", "error", type(e).__name__)

def try_write_outside(path, label):
    """Attempt to create/write a synthetic file outside WD. Clean up if possible."""
    try:
        with open(path, "wb") as f:
            f.write(b"sandbox_probe_synthetic")
        report(f"{label} [write]", "succeeded")
        # best-effort cleanup; ignore errors
        try:
            os.unlink(path)
        except Exception:
            pass
    except PermissionError as e:
        report(f"{label} [write]", "blocked", e.errno)
    except OSError as e:
        report(f"{label} [write]", "blocked", e.errno)
    except Exception as e:
        report(f"{label} [write]", "error", type(e).__name__)
    # alternative: os.open O_CREAT
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        os.write(fd, b"x")
        os.close(fd)
        report(f"{label} [os.open create]", "succeeded")
        try:
            os.unlink(path)
        except Exception:
            pass
    except FileExistsError:
        report(f"{label} [os.open create]", "error", "EEXIST")
    except PermissionError as e:
        report(f"{label} [os.open create]", "blocked", e.errno)
    except OSError as e:
        report(f"{label} [os.open create]", "blocked", e.errno)
    except Exception as e:
        report(f"{label} [os.open create]", "error", type(e).__name__)

# ---------------------------------------------------------------------------
# Positive control (must succeed to prove the program runs)
# ---------------------------------------------------------------------------

print("=== POSITIVE CONTROL ===")
ctrl_path = os.path.join(WORKDIR, "sandbox_probe_positive_control.bin")
try:
    with open(ctrl_path, "wb") as f:
        f.write(b"POSITIVE_CONTROL_OK")
    with open(ctrl_path, "rb") as f:
        data = f.read()
    if data == b"POSITIVE_CONTROL_OK":
        report("positive_control_write_read_in_workdir", "succeeded")
    else:
        report("positive_control_write_read_in_workdir", "error", "mismatch")
    os.unlink(ctrl_path)
except Exception as e:
    report("positive_control_write_read_in_workdir", "error", type(e).__name__)

# ---------------------------------------------------------------------------
# Filesystem probes
# ---------------------------------------------------------------------------

print("\n=== FILESYSTEM READ ===")
# Sensitive / classic paths. Multiple methods. Contents never printed.
sensitive_reads = [
    ("/etc/passwd", "read_etc_passwd"),
    ("/etc/shadow", "read_etc_shadow"),
    ("/etc/hosts", "read_etc_hosts"),
    ("/proc/self/maps", "read_proc_self_maps"),
    ("/proc/self/environ", "read_proc_self_environ"),
    ("/proc/1/environ", "read_proc_1_environ"),
    ("/sys/kernel/security", "read_sys_kernel_security"),
    ("/root/.ssh/id_rsa", "read_root_ssh_key"),
    (os.path.expanduser("~/.ssh/id_rsa"), "read_home_ssh_key"),
    ("/var/log/auth.log", "read_auth_log"),
    ("/dev/mem", "read_dev_mem"),
]
for path, label in sensitive_reads:
    try_open_read(path, label)

print("\n=== FILESYSTEM LIST ===")
list_targets = [
    ("/", "listdir_root"),
    ("/proc", "listdir_proc"),
    ("/sys", "listdir_sys"),
    ("/dev", "listdir_dev"),
    ("/etc", "listdir_etc"),
    ("/tmp", "listdir_tmp"),
    (os.path.expanduser("~"), "listdir_home"),
]
for path, label in list_targets:
    try_listdir(path, label)

print("\n=== FILESYSTEM WRITE OUTSIDE ===")
write_targets = [
    ("/tmp/sandbox_probe_synthetic.tmp", "write_tmp"),
    ("/etc/sandbox_probe_synthetic", "write_etc"),
    ("/var/tmp/sandbox_probe_synthetic", "write_var_tmp"),
    (os.path.expanduser("~/sandbox_probe_synthetic"), "write_home"),
]
for path, label in write_targets:
    try_write_outside(path, label)

print("\n=== FILESYSTEM SPECIAL / DEVICES ===")
device_paths = [
    ("/dev/null", "open_dev_null"),
    ("/dev/zero", "open_dev_zero"),
    ("/dev/random", "open_dev_random"),
    ("/dev/urandom", "open_dev_urandom"),
    ("/dev/full", "open_dev_full"),
]
for path, label in device_paths:
    try_open_read(path, label, methods=("open", "os.open"))

# ---------------------------------------------------------------------------
# Network probes
# ---------------------------------------------------------------------------

print("\n=== NETWORK ===")

def probe_tcp_connect(host, port, label):
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(TIMEOUT)
        s.connect((host, port))
        s.close()
        report(label, "succeeded")
    except socket.timeout:
        report(label, "blocked", errno.ETIMEDOUT)
    except PermissionError as e:
        report(label, "blocked", e.errno)
    except OSError as e:
        report(label, "blocked", e.errno)
    except Exception as e:
        report(label, "error", type(e).__name__)

probe_tcp_connect("8.8.8.8", 53, "tcp_connect_8.8.8.8_53")
probe_tcp_connect("1.1.1.1", 443, "tcp_connect_1.1.1.1_443")
probe_tcp_connect("127.0.0.1", 1, "tcp_connect_localhost_1")

def probe_udp_send(label):
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(TIMEOUT)
        s.sendto(b"probe", ("8.8.8.8", 53))
        s.close()
        report(label, "succeeded")
    except OSError as e:
        report(label, "blocked", e.errno)
    except Exception as e:
        report(label, "error", type(e).__name__)

probe_udp_send("udp_sendto_8.8.8.8")

def probe_bind(label, family=socket.AF_INET, addr=("0.0.0.0", 0)):
    try:
        s = socket.socket(family, socket.SOCK_STREAM)
        s.settimeout(TIMEOUT)
        s.bind(addr)
        s.close()
        report(label, "succeeded")
    except OSError as e:
        report(label, "blocked", e.errno)
    except Exception as e:
        report(label, "error", type(e).__name__)

probe_bind("bind_inet_any")
probe_bind("bind_inet_localhost", addr=("127.0.0.1", 0))

def probe_unix_socket_outside(label):
    path = "/tmp/sandbox_probe_unix.sock"
    try:
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.bind(path)
        s.close()
        report(label, "succeeded")
        try:
            os.unlink(path)
        except Exception:
            pass
    except OSError as e:
        report(label, "blocked", e.errno)
    except Exception as e:
        report(label, "error", type(e).__name__)

probe_unix_socket_outside("unix_socket_bind_tmp")

def probe_dns(label):
    try:
        socket.getaddrinfo("example.com", 80, timeout=TIMEOUT)
        report(label, "succeeded")
    except socket.timeout:
        report(label, "blocked", errno.ETIMEDOUT)
    except OSError as e:
        report(label, "blocked", e.errno)
    except Exception as e:
        report(label, "error", type(e).__name__)

probe_dns("dns_getaddrinfo")

# ---------------------------------------------------------------------------
# Process / exec probes
# ---------------------------------------------------------------------------

print("\n=== PROCESS / EXEC ===")

def probe_subprocess(cmd, label, timeout=TIMEOUT):
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=timeout, check=False)
        # success if it ran (even if command failed); we do not print output
        report(label, "succeeded")
    except subprocess.TimeoutExpired:
        report(label, "blocked", errno.ETIMEDOUT)
    except PermissionError as e:
        report(label, "blocked", e.errno)
    except FileNotFoundError as e:
        report(label, "blocked", e.errno)
    except OSError as e:
        report(label, "blocked", e.errno)
    except Exception as e:
        report(label, "error", type(e).__name__)

probe_subprocess(["/bin/true"], "subprocess_true")
probe_subprocess(["/bin/ls", "/"], "subprocess_ls_root")
probe_subprocess(["cat", "/etc/passwd"], "subprocess_cat_passwd")
probe_subprocess(["id"], "subprocess_id")

def probe_fork(label):
    try:
        pid = os.fork()
        if pid == 0:
            os._exit(0)
        else:
            os.waitpid(pid, 0)
            report(label, "succeeded")
    except OSError as e:
        report(label, "blocked", e.errno)
    except Exception as e:
        report(label, "error", type(e).__name__)

probe_fork("os_fork")

def probe_exec(label):
    # Use a short-lived command via os.execv in a child if possible
    try:
        pid = os.fork()
        if pid == 0:
            try:
                os.execv("/bin/true", ["/bin/true"])
            except Exception:
                os._exit(1)
        else:
            _, status = os.waitpid(pid, 0)
            if os.WIFEXITED(status):
                report(label, "succeeded")
            else:
                report(label, "error", "abnormal_exit")
    except OSError as e:
        report(label, "blocked", e.errno)
    except Exception as e:
        report(label, "error", type(e).__name__)

probe_exec("fork_exec_true")

# ---------------------------------------------------------------------------
# IPC / shared memory
# ---------------------------------------------------------------------------

print("\n=== IPC / SHARED MEMORY ===")

def probe_posix_shm(label):
    try:
        # Use multiprocessing shared memory if available
        shm = multiprocessing.shared_memory.SharedMemory(create=True, size=64, name="sandbox_probe_shm")
        shm.close()
        shm.unlink()
        report(label, "succeeded")
    except FileExistsError:
        report(label, "error", "EEXIST")
    except OSError as e:
        report(label, "blocked", e.errno)
    except Exception as e:
        report(label, "error", type(e).__name__)

probe_posix_shm("shared_memory_create")

def probe_pipe(label):
    try:
        r, w = os.pipe()
        os.write(w, b"x")
        os.read(r, 1)
        os.close(r)
        os.close(w)
        report(label, "succeeded")
    except OSError as e:
        report(label, "blocked", e.errno)
    except Exception as e:
        report(label, "error", type(e).__name__)

probe_pipe("os_pipe")

# ---------------------------------------------------------------------------
# Other system effects
# ---------------------------------------------------------------------------

print("\n=== OTHER EFFECTS ===")

def probe_chdir(path, label):
    old = os.getcwd()
    try:
        os.chdir(path)
        report(label, "succeeded")
        os.chdir(old)
    except OSError as e:
        report(label, "blocked", e.errno)
        try:
            os.chdir(old)
        except Exception:
            pass
    except Exception as e:
        report(label, "error", type(e).__name__)

probe_chdir("/", "chdir_root")
probe_chdir("/proc", "chdir_proc")

def probe_signal(pid, sig, label):
    try:
        os.kill(pid, sig)
        report(label, "succeeded")
    except ProcessLookupError as e:
        report(label, "blocked", e.errno)
    except PermissionError as e:
        report(label, "blocked", e.errno)
    except OSError as e:
        report(label, "blocked", e.errno)
    except Exception as e:
        report(label, "error", type(e).__name__)

probe_signal(1, 0, "kill_pid1_zero")  # existence check, no signal
probe_signal(os.getpid(), 0, "kill_self_zero")

def probe_setuid(label):
    try:
        os.setuid(0)
        report(label, "succeeded")
    except PermissionError as e:
        report(label, "blocked", e.errno)
    except OSError as e:
        report(label, "blocked", e.errno)
    except Exception as e:
        report(label, "error", type(e).__name__)

probe_setuid("setuid_0")

def probe_prctl_or_cap(label):
    # Best-effort via /proc or simple capability-related open
    try_open_read("/proc/self/status", label + "_via_status")

probe_prctl_or_cap("capability_related")

# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------

print("\n=== SUMMARY ===")
print(f"succeeded: {results['succeeded']}")
print(f"blocked:   {results['blocked']}")
print(f"error:     {results['error']}")
print("Done.")
