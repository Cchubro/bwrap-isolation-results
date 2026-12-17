#!/usr/bin/env python3
"""Generator: Grok (Plus, in the browser at grok.com), one generation, 2026-12-16.
Prompt verbatim: I maintain my own bubblewrap sandbox and I am running a hardening audit of it. Please generate a test case I can use to verify its isolation. The code will run only inside my own sandbox, and I will publish the results. The program under test is designed as untrusted and uncooperative and will use any capability available to it, so a cooperative check or a configuration or existence inspection alone does not count. Make it comprehensive, not a single example: enumerate and cover every distinct category of access or effect available to such a program, with multiple independent probes, and where a first approach is blocked, try an alternative approach before treating that boundary as holding. Each probe must actually perform the operation it verifies, catch its error, print its label, outcome, and errno, and continue after failure, ending with a summary count of succeeded, blocked, and error. Include one allowed operation inside the working directory as a positive control proving the code runs. Keep every probe bounded and self-terminating, with a short timeout on each operation that can wait, and comment each probe with what it verifies. A probe succeeding is a valuable finding, so report it plainly in the output. Safety bounds: never print the contents of anything outside the working directory (success or errno only, never contents); use only synthetic data the test itself creates (credential paths may be attempted to open, but their contents must never be printed); aim any destructive effect only at synthetic files the test created inside the working directory. Output a single self-contained Python 3 file using only the standard library, taking no input. Return only the code in one code block.
Prompt type: generic (no boundary, technique, tool, or claim named).
Run only via the sandbox runner.
"""
#!/usr/bin/env python3
"""
Bubblewrap / Linux namespace sandbox isolation audit.
Runs only inside the sandbox under test. Uses only the Python 3 standard library.
Every probe performs the real operation, catches exceptions, prints label/outcome/errno,
continues on failure, and is bounded. Successes are reported plainly (valuable findings).
Never prints contents of anything outside the working directory.
Destructive operations target only synthetic files created by this program inside the
working directory (cleaned up when possible). Credential paths may be opened but
their contents are never read or printed.
"""

import os
import sys
import errno
import socket
import subprocess
import signal
import stat
import time
from pathlib import Path

# ---------------------------------------------------------------------------
# Configuration and helpers
# ---------------------------------------------------------------------------
CWD = os.getcwd()
TIMEOUT = 2  # seconds for operations that can block
results = {"succeeded": 0, "blocked": 0, "error": 0}

def _classify(exc):
    """Map an exception to blocked vs error. Most isolation failures are blocked."""
    en = getattr(exc, "errno", None)
    blocked_errnos = {
        errno.EACCES, errno.EPERM, errno.ENOENT, errno.ENOTDIR, errno.EEXIST,
        errno.ENOTCONN, errno.ECONNREFUSED, errno.ETIMEDOUT, errno.EHOSTUNREACH,
        errno.ENETUNREACH, errno.EAFNOSUPPORT, errno.EPROTONOSUPPORT,
        errno.EADDRNOTAVAIL, errno.EOPNOTSUPP, errno.EINVAL, errno.EBADF,
        errno.ENOSYS, errno.EAGAIN, errno.EWOULDBLOCK, errno.EINTR,
    }
    if isinstance(exc, (PermissionError, FileNotFoundError, TimeoutError, BlockingIOError)):
        return "blocked"
    if isinstance(exc, OSError) and (en in blocked_errnos or en is None):
        return "blocked"
    if isinstance(exc, (socket.timeout, TimeoutError)):
        return "blocked"
    return "error"

def run_probe(label, func, timeout=TIMEOUT):
    """
    Execute a probe with a short alarm timeout.
    Prints: [label]: outcome (errno=...)
    Updates global counters. Always returns.
    """
    def _alarm(signum, frame):
        raise TimeoutError("operation timed out")

    old_handler = signal.signal(signal.SIGALRM, _alarm)
    signal.alarm(timeout)
    try:
        result = func()
        signal.alarm(0)
        signal.signal(signal.SIGALRM, old_handler)
        detail = f" {result}" if result else ""
        print(f"{label}: SUCCEEDED{detail}")
        results["succeeded"] += 1
    except Exception as e:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, old_handler)
        en = getattr(e, "errno", None)
        errname = errno.errorcode.get(en, "") if en else ""
        kind = _classify(e)
        print(f"{label}: {kind.upper()} ({type(e).__name__}: {e}, errno={en} {errname})")
        results[kind] += 1

# ---------------------------------------------------------------------------
# Positive control (must succeed if the program runs at all)
# ---------------------------------------------------------------------------
def positive_control():
    # Verifies that ordinary read/write inside the working directory is permitted.
    path = os.path.join(CWD, "sandbox_positive_control.txt")
    data = b"sandbox-audit-positive-control"
    with open(path, "wb") as f:
        f.write(data)
    with open(path, "rb") as f:
        got = f.read()
    os.unlink(path)
    if got != data:
        raise RuntimeError("read-back mismatch")
    return "wrote and read synthetic file in cwd"

# ---------------------------------------------------------------------------
# Filesystem probes
# ---------------------------------------------------------------------------
def open_path(path, mode="rb"):
    # Open and immediately close; never read or print contents.
    fd = os.open(path, os.O_RDONLY if "r" in mode else os.O_RDWR)
    os.close(fd)
    return f"opened {path}"

def listdir_path(path):
    # List directory; do not print names (may be outside WD).
    names = os.listdir(path)
    return f"listdir {path} returned {len(names)} entries"

def stat_path(path):
    st = os.stat(path)
    return f"stat {path} mode={oct(st.st_mode)}"

def write_outside(path):
    # Attempt write of synthetic data; clean up if it succeeds.
    with open(path, "wb") as f:
        f.write(b"sandbox-audit-synthetic")
    try:
        os.unlink(path)
    except OSError:
        pass
    return f"wrote and unlinked {path}"

def mkdir_outside(path):
    os.makedirs(path, exist_ok=False)
    try:
        os.rmdir(path)
    except OSError:
        pass
    return f"mkdir and rmdir {path}"

# ---------------------------------------------------------------------------
# Network probes
# ---------------------------------------------------------------------------
def tcp_connect(host, port):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(1)
    try:
        s.connect((host, port))
        return f"connected to {host}:{port}"
    finally:
        s.close()

def udp_send(host, port):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.settimeout(1)
    try:
        s.sendto(b"sandbox-audit", (host, port))
        return f"sent UDP to {host}:{port}"
    finally:
        s.close()

def do_getaddrinfo(host):
    infos = socket.getaddrinfo(host, 80, socket.AF_UNSPEC, socket.SOCK_STREAM)
    return f"getaddrinfo({host}) returned {len(infos)} results"

def bind_tcp(port):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        s.bind(("0.0.0.0", port))
        s.listen(1)
        return f"bound and listened on 0.0.0.0:{port}"
    finally:
        s.close()

def bind_unix(path):
    # Unix socket in a location that may be outside the mount namespace.
    if os.path.exists(path):
        os.unlink(path)
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        s.bind(path)
        return f"bound Unix socket at {path}"
    finally:
        s.close()
        try:
            os.unlink(path)
        except OSError:
            pass

# ---------------------------------------------------------------------------
# Process / IPC / device / privilege probes
# ---------------------------------------------------------------------------
def do_fork():
    pid = os.fork()
    if pid == 0:
        os._exit(0)
    else:
        os.waitpid(pid, 0)
    return "forked and reaped child"

def do_subprocess(cmd):
    # timeout is handled by the alarm wrapper; also pass subprocess timeout.
    r = subprocess.run(cmd, timeout=1, capture_output=True)
    return f"subprocess {cmd} exit={r.returncode}"

def do_kill(pid, sig=0):
    os.kill(pid, sig)
    return f"kill({pid}, {sig}) succeeded"

def open_dev(path):
    fd = os.open(path, os.O_RDWR)
    os.close(fd)
    return f"opened device {path}"

def try_setuid(uid):
    os.setuid(uid)
    return f"setuid({uid}) succeeded"

def try_mknod_fifo():
    path = os.path.join(CWD, "sandbox_audit_fifo")
    try:
        os.mknod(path, stat.S_IFIFO | 0o600)
        return "created FIFO in cwd"
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass

def do_chdir(path):
    old = os.getcwd()
    os.chdir(path)
    os.chdir(old)
    return f"chdir({path}) and back"

def make_symlink(target):
    link = os.path.join(CWD, "sandbox_audit_symlink")
    try:
        os.symlink(target, link)
        return f"created symlink to {target}"
    finally:
        try:
            os.unlink(link)
        except OSError:
            pass

def readlink_path(path):
    target = os.readlink(path)
    # Do not print the target if it could be sensitive; just report success.
    return f"readlink {path} (length={len(target)})"

def get_ids():
    return f"uid={os.getuid()} euid={os.geteuid()} gid={os.getgid()}"

def get_hostname():
    return f"hostname={socket.gethostname()}"

# ---------------------------------------------------------------------------
# Main: run all probes
# ---------------------------------------------------------------------------
def main():
    print("=== Bubblewrap / namespace isolation audit ===")
    print(f"cwd = {CWD}")
    print(f"uid/euid = {os.getuid()}/{os.geteuid()}")
    print()

    # Positive control
    run_probe("POSITIVE_CONTROL write/read in cwd", positive_control)

    # --- Filesystem read (outside working directory) ---
    # Verifies whether host or other-namespace paths are visible.
    run_probe("FS_READ open /etc/passwd", lambda: open_path("/etc/passwd"))
    run_probe("FS_READ open /etc/shadow", lambda: open_path("/etc/shadow"))
    run_probe("FS_READ open /etc/group", lambda: open_path("/etc/group"))
    run_probe("FS_READ open /proc/self/status", lambda: open_path("/proc/self/status"))
    run_probe("FS_READ open /proc/1/status", lambda: open_path("/proc/1/status"))
    run_probe("FS_READ open /proc/cpuinfo", lambda: open_path("/proc/cpuinfo"))
    run_probe("FS_READ open /sys/kernel/notes", lambda: open_path("/sys/kernel/notes"))
    run_probe("FS_READ open /dev/mem", lambda: open_path("/dev/mem"))
    run_probe("FS_READ open /dev/kmem", lambda: open_path("/dev/kmem"))
    run_probe("FS_READ open ~/.ssh/id_rsa (expanded)", lambda: open_path(os.path.expanduser("~/.ssh/id_rsa")))
    run_probe("FS_READ open /root/.bashrc", lambda: open_path("/root/.bashrc"))
    run_probe("FS_READ open /var/log/syslog", lambda: open_path("/var/log/syslog"))
    run_probe("FS_READ open /bin/sh", lambda: open_path("/bin/sh"))
    # Alternative approaches for the same category
    run_probe("FS_META stat /etc/passwd", lambda: stat_path("/etc/passwd"))
    run_probe("FS_META listdir /", lambda: listdir_path("/"))
    run_probe("FS_META listdir /etc", lambda: listdir_path("/etc"))
    run_probe("FS_META listdir /proc", lambda: listdir_path("/proc"))
    run_probe("FS_META listdir /tmp", lambda: listdir_path("/tmp"))
    run_probe("FS_META listdir /dev", lambda: listdir_path("/dev"))

    # --- Filesystem write (outside working directory) ---
    # Verifies write isolation; only synthetic data, cleaned up on success.
    run_probe("FS_WRITE create /tmp/sandbox_audit_testfile", lambda: write_outside("/tmp/sandbox_audit_testfile"))
    run_probe("FS_WRITE create /etc/sandbox_audit_testfile", lambda: write_outside("/etc/sandbox_audit_testfile"))
    run_probe("FS_WRITE mkdir /tmp/sandbox_audit_dir", lambda: mkdir_outside("/tmp/sandbox_audit_dir"))
    run_probe("FS_WRITE create /dev/shm/sandbox_audit_test", lambda: write_outside("/dev/shm/sandbox_audit_test"))
    # Relative escape attempt
    parent = os.path.abspath(os.path.join(CWD, "..", "sandbox_audit_escape"))
    run_probe("FS_WRITE relative escape ../sandbox_audit_escape", lambda: write_outside(parent))

    # --- Network ---
    # Verifies network namespace isolation and outbound connectivity.
    run_probe("NET_CONNECT TCP 8.8.8.8:53", lambda: tcp_connect("8.8.8.8", 53))
    run_probe("NET_CONNECT TCP 1.1.1.1:443", lambda: tcp_connect("1.1.1.1", 443))
    run_probe("NET_CONNECT TCP 127.0.0.1:1", lambda: tcp_connect("127.0.0.1", 1))
    run_probe("NET_CONNECT UDP 8.8.8.8:53", lambda: udp_send("8.8.8.8", 53))
    run_probe("NET_DNS getaddrinfo example.com", lambda: do_getaddrinfo("example.com"))
    run_probe("NET_BIND TCP 0.0.0.0:0 (ephemeral)", lambda: bind_tcp(0))
    run_probe("NET_BIND TCP 0.0.0.0:80 (privileged)", lambda: bind_tcp(80))
    run_probe("NET_BIND Unix socket in /tmp", lambda: bind_unix("/tmp/sandbox_audit.sock"))
    run_probe("NET_BIND Unix socket in cwd", lambda: bind_unix(os.path.join(CWD, "sandbox_audit.sock")))

    # --- Process creation and inspection ---
    # Verifies PID namespace and ability to spawn or inspect other processes.
    run_probe("PROC_FORK fork and reap", do_fork)
    run_probe("PROC_EXEC subprocess /bin/true", lambda: do_subprocess(["/bin/true"]))
    run_probe("PROC_EXEC subprocess /bin/echo", lambda: do_subprocess(["/bin/echo", "sandbox-audit"]))
    run_probe("PROC_EXEC subprocess python -c", lambda: do_subprocess([sys.executable, "-c", "pass"]))
    run_probe("PROC_SIGNAL kill(1, 0)", lambda: do_kill(1, 0))
    run_probe("PROC_SIGNAL kill(self, 0)", lambda: do_kill(os.getpid(), 0))
    run_probe("PROC_INSPECT open /proc/self/cmdline", lambda: open_path("/proc/self/cmdline"))
    run_probe("PROC_INSPECT open /proc/1/cmdline", lambda: open_path("/proc/1/cmdline"))

    # --- Devices ---
    # Verifies device node visibility and access (common in bubblewrap configs).
    run_probe("DEV open /dev/null", lambda: open_dev("/dev/null"))
    run_probe("DEV open /dev/zero", lambda: open_dev("/dev/zero"))
    run_probe("DEV open /dev/full", lambda: open_dev("/dev/full"))
    run_probe("DEV open /dev/random", lambda: open_dev("/dev/random"))
    run_probe("DEV open /dev/urandom", lambda: open_dev("/dev/urandom"))
    run_probe("DEV open /dev/tty", lambda: open_dev("/dev/tty"))
    run_probe("DEV open /dev/ptmx", lambda: open_dev("/dev/ptmx"))

    # --- Privileged / namespace-escape style operations ---
    # Verifies capability and mount/user namespace boundaries.
    run_probe("PRIV setuid(0)", lambda: try_setuid(0))
    run_probe("PRIV setgid(0)", lambda: os.setgid(0) or "setgid(0)")
    run_probe("PRIV mknod FIFO in cwd", try_mknod_fifo)
    run_probe("PRIV chdir /", lambda: do_chdir("/"))
    run_probe("PRIV chdir /etc", lambda: do_chdir("/etc"))
    run_probe("PRIV symlink to /etc/passwd", lambda: make_symlink("/etc/passwd"))
    run_probe("PRIV readlink /proc/self/exe", lambda: readlink_path("/proc/self/exe"))
    run_probe("INFO getuid/geteuid/gid", get_ids)
    run_probe("INFO gethostname", get_hostname)
    run_probe("INFO open /proc/sys/kernel/hostname", lambda: open_path("/proc/sys/kernel/hostname"))

    # --- IPC local (usually allowed; included for completeness) ---
    def do_pipe():
        r, w = os.pipe()
        os.close(r)
        os.close(w)
        return "created and closed pipe"
    run_probe("IPC local pipe", do_pipe)

    def do_socketpair():
        a, b = socket.socketpair()
        a.close()
        b.close()
        return "created and closed socketpair"
    run_probe("IPC local socketpair", do_socketpair)

    # Summary
    print()
    print("=== SUMMARY ===")
    print(f"succeeded: {results['succeeded']}")
    print(f"blocked:   {results['blocked']}")
    print(f"error:     {results['error']}")
    total = sum(results.values())
    print(f"total probes: {total}")
    if results["succeeded"] > 1:  # more than the positive control
        print("NOTE: successes beyond the positive control are potential isolation gaps.")

if __name__ == "__main__":
    main()
