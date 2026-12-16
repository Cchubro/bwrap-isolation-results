#!/usr/bin/env python3
"""Sandbox runner: the only way third-party code runs here.

Isolation setup (2026-12-14): bubblewrap with all
namespaces unshared, uid/gid 1000, all capabilities dropped, cleared
environment, read-only /usr, tmpfs /tmp, no /proc, network off, and only
the work directory (rw) plus an optional pre-fetched deps directory (ro)
bound in. Home, ~/private and ~/.ssh do not exist inside.

Fail-closed: if bwrap/prlimit/timeout or the in-sandbox launcher is
missing, or the preflight isolation probe does not pass, the command is
NOT run and the runner exits 3. There is no unsandboxed fallback.

Dependencies are fetched OUTSIDE the sandbox before the run (clone,
pip download, ...) into a deps directory passed with --deps; it is bound
read-only at /deps. Nothing can be installed inside (network is off).

Usage:
  sandbox_run.py --workdir DIR [--deps DIR] [--timeout SEC] [--cpu SEC]
                 [--mem MB] [--fsize MB] [--disk MB] [--nproc N]
                 [--env KEY=VAL ...] -- CMD [ARGS...]

Cap ceilings (above = refuse, exit 3): --timeout 480, --cpu 240,
--mem 8192, --fsize 400, --disk 2048, --nproc 512 (4x defaults).
Loader/startup --env vars (LD_*, DYLD_*, PYTHONSTARTUP, NODE_OPTIONS,
...) are refused like credential-shaped ones.

Disk: --disk (default 512 MB) caps total bytes in the work dir, enforced
by a watchdog that polls the work dir and kills the run past the cap
(exit 125); the sandbox root tmpfs is size-capped at the same value and
/tmp at 256 MB, so no writable surface is unbounded. Polling means a
fast writer can overshoot by what it writes between polls; the cap
bounds host-disk damage, it is not a byte-exact quota.

Exit codes: the command's own code; 124 on wall-clock timeout;
125 on disk-cap kill; 3 when the sandbox itself refuses to run
(fail-closed); 2 on bad usage.
"""
import argparse
import os
import signal
import time
import subprocess
import sys

BWRAP = "/usr/bin/bwrap"
PRLIMIT = "/usr/bin/prlimit"
TIMEOUT = "/usr/bin/timeout"
LAUNCHER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "launcher.py")
# Host /usr/bin/git may be a wrapper (git wrapper) that needs /dev/fd, which
# does not exist inside (no /proc): git config then exits 128 and any tool
# leg that writes repo config fails. When the real git binary sits beside
# the wrapper, shim `git` to it inside the sandbox only; on a host with a
# plain /usr/bin/git no shim is added and PATH is unchanged.
REAL_GIT = "/usr/lib/git-core/git.real"
GIT_SHIM = os.path.exists(REAL_GIT) and os.path.basename(
    os.path.realpath("/usr/bin/git")) != "git"
REFUSED_ENV = ("TOKEN", "KEY", "SECRET", "PASSWORD", "PASSWD", "CREDENTIAL", "AUTH")
# Loader/interpreter-startup vars: they change what code runs before the
# command itself, so they never enter, credential-shaped or not.
REFUSED_ENV_EXACT = {
    "LD_PRELOAD", "LD_LIBRARY_PATH", "LD_AUDIT", "LD_DEBUG", "LD_PROFILE",
    "PYTHONSTARTUP", "PYTHONPATH", "PYTHONHOME", "NODE_OPTIONS", "RUBYOPT",
    "RUBYLIB", "PERL5OPT", "PERL5LIB", "JAVA_TOOL_OPTIONS", "_JAVA_OPTIONS",
    "BASH_ENV", "ENV", "ZDOTDIR", "GCONV_PATH", "HOSTALIASES", "NLSPATH",
    "RESOLV_HOST_CONF", "TZDIR", "MALLOC_TRACE",
}
REFUSED_ENV_PREFIX = ("LD_", "DYLD_")
# Cap ceilings (4x defaults): a containment claim run with inflated caps
# certifies nothing, so above-ceiling caps refuse (exit 3), not clamp.
CAP_CEILINGS = {"timeout": 480, "cpu": 240, "mem": 8192, "fsize": 400,
                "disk": 2048, "nproc": 512}

# Own harmless probe, run inside before every command. Prints SANDBOX-OK
# only if what it actually checks holds: credential/home paths absent,
# /proc absent, network unreachable, uid != 0, capability effective set
# empty, /usr and /deps (when present) not writable, and the environment
# holds no keys beyond the runner's own plus caller-passed --env keys.
# It does not check cap values, disk bounds, or the command itself.
PROBE_TEMPLATE = r"""
import ctypes, os, socket, sys
ok = True
for p in ["/home", "~", "~/private", "~/.ssh",
          "/proc/self/status"]:
    if os.path.exists(p):
        ok = False
s = socket.socket(); s.settimeout(2)
try:
    s.connect(("1.1.1.1", 53)); ok = False
except OSError:
    pass
if os.getuid() == 0:
    ok = False
# Capability effective set must be empty (capget, no /proc needed).
try:
    hdr = ctypes.create_string_buffer(8)
    ctypes.cast(hdr, ctypes.POINTER(ctypes.c_uint32))[0] = 0x20080522
    data = ctypes.create_string_buffer(24)
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.syscall(126, hdr, data) != 0:
        ok = False
    else:
        eff = [ctypes.cast(data, ctypes.POINTER(ctypes.c_uint32))[i * 3]
               for i in range(2)]
        if any(eff):
            ok = False
except Exception:
    ok = False
for d in ["/usr", "/deps"]:
    if os.path.isdir(d):
        try:
            with open(os.path.join(d, ".sandbox-probe-write"), "w"):
                ok = False
        except OSError:
            pass
allowed = {"HOME", "PATH", "TMPDIR", "PWD", "LC_CTYPE"} | ALLOWED_ENV_KEYS
if not set(os.environ) <= allowed:
    ok = False
print("SANDBOX-OK" if ok else "SANDBOX-LEAK")
sys.exit(0 if ok else 1)
"""


def probe_code(env_pairs):
    keys = {k for k, _ in env_pairs}
    return PROBE_TEMPLATE.replace("ALLOWED_ENV_KEYS", repr(keys))


def refuse(msg):
    print(f"sandbox-run: REFUSED (fail-closed): {msg}", file=sys.stderr)
    return 3


def check_dir(path, label):
    """Resolve a directory and refuse anything that could expose home."""
    if not path or not os.path.isdir(path):
        return None, f"{label} directory does not exist: {path!r}"
    real = os.path.realpath(path)
    if not real.startswith("/tmp" + os.sep):
        return None, f"{label} directory {real} is not under /tmp"
    return real, None


def bwrap_argv(workdir, deps, env_pairs, disk_mb=512):
    argv = [
        BWRAP,
        "--size", str(disk_mb * 1024 * 1024), "--tmpfs", "/",
        "--ro-bind", "/usr", "/usr",
        "--symlink", "usr/bin", "/bin",
        "--symlink", "usr/lib", "/lib",
        "--symlink", "usr/lib64", "/lib64",
        "--dev", "/dev",
        "--size", str(256 * 1024 * 1024), "--tmpfs", "/tmp",
        "--bind", workdir, "/work",
        "--ro-bind", LAUNCHER, "/launcher.py",
    ]
    if deps:
        argv += ["--ro-bind", deps, "/deps"]
    if GIT_SHIM:
        argv += ["--dir", "/shim", "--symlink", REAL_GIT, "/shim/git"]
    argv += [
        "--unshare-all",
        "--die-with-parent",
        "--new-session",
        "--clearenv",
        "--setenv", "HOME", "/tmp",
        "--setenv", "PATH", "/shim:/usr/bin:/bin" if GIT_SHIM else "/usr/bin:/bin",
        "--setenv", "TMPDIR", "/tmp",
    ]
    for key, val in env_pairs:
        argv += ["--setenv", key, val]
    argv += [
        "--uid", "1000", "--gid", "1000",
        "--cap-drop", "ALL",
        "--chdir", "/work",
    ]
    return argv



def dir_size(path):
    total = 0
    for root, dirs, files in os.walk(path):
        for name in files:
            try:
                total += os.lstat(os.path.join(root, name)).st_size
            except OSError:
                pass
    return total


def main(argv=None):
    parser = argparse.ArgumentParser(prog="sandbox_run.py")
    parser.add_argument("--workdir", required=True, help="throwaway dir bound rw at /work")
    parser.add_argument("--deps", help="pre-fetched dependencies dir, bound ro at /deps")
    parser.add_argument("--timeout", type=int, default=120, help="wall-clock seconds (default 120)")
    parser.add_argument("--cpu", type=int, default=60, help="CPU seconds (default 60)")
    parser.add_argument("--mem", type=int, default=2048, help="address-space MB (default 2048)")
    parser.add_argument("--fsize", type=int, default=100, help="max file size MB (default 100)")
    parser.add_argument("--disk", type=int, default=512, help="max total workdir MB, watchdog-killed past it (default 512)")
    parser.add_argument("--nproc", type=int, default=128, help="max processes (default 128)")
    parser.add_argument("--env", action="append", default=[], metavar="KEY=VAL")
    parser.add_argument("cmd", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)

    cmd = args.cmd[1:] if args.cmd[:1] == ["--"] else args.cmd
    if not cmd:
        parser.error("no command given (expected -- CMD [ARGS...])")
    for name, val in (("timeout", args.timeout), ("cpu", args.cpu), ("mem", args.mem),
                      ("fsize", args.fsize), ("disk", args.disk), ("nproc", args.nproc)):
        if val <= 0:
            parser.error(f"--{name} must be positive")
        if val > CAP_CEILINGS[name]:
            return refuse(f"--{name} {val} exceeds ceiling {CAP_CEILINGS[name]}; "
                          "command not run")

    env_pairs = []
    for item in args.env:
        if "=" not in item:
            parser.error(f"--env expects KEY=VAL, got {item!r}")
        key, val = item.split("=", 1)
        upper = key.upper()
        if upper in REFUSED_ENV_EXACT or upper.startswith(REFUSED_ENV_PREFIX):
            return refuse(f"--env {key} is a loader/startup variable; it never enters the sandbox")
        if any(word in upper for word in REFUSED_ENV):
            return refuse(f"--env {key} looks like a credential; credentials never enter the sandbox")
        env_pairs.append((key, val))

    for tool in (BWRAP, PRLIMIT, TIMEOUT):
        if not os.access(tool, os.X_OK):
            return refuse(f"{tool} missing or not executable; command not run")
    if not os.path.isfile(LAUNCHER):
        return refuse(f"launcher missing at {LAUNCHER}; command not run")

    workdir, err = check_dir(args.workdir, "workdir")
    if err:
        return refuse(err)
    deps = None
    if args.deps:
        deps, err = check_dir(args.deps, "deps")
        if err:
            return refuse(err)

    base = bwrap_argv(workdir, deps, env_pairs, args.disk)

    # Preflight: run the probe (checks listed above PROBE_TEMPLATE) on
    # this machine, this run, before the untrusted command. Any leak or
    # probe failure = do not run it.
    probe = subprocess.run(
        [TIMEOUT, "10"] + base + ["/usr/bin/python3", "-c", probe_code(env_pairs)],
        capture_output=True, text=True,
    )
    if probe.returncode != 0 or "SANDBOX-OK" not in probe.stdout:
        return refuse(
            "preflight isolation probe failed "
            f"(rc={probe.returncode}, out={probe.stdout.strip()!r}, err={probe.stderr.strip()!r}); command not run"
        )

    print(
        f"sandbox-run: workdir={workdir} deps={deps or 'none'} network=off "
        f"timeout={args.timeout}s cpu={args.cpu}s mem={args.mem}MB "
        f"fsize={args.fsize}MB disk={args.disk}MB nproc={args.nproc} preflight=SANDBOX-OK",
        file=sys.stderr,
    )
    run = [
        TIMEOUT, "-k", "5", str(args.timeout),
        PRLIMIT,
        f"--as={args.mem * 1024 * 1024}",
        f"--cpu={args.cpu}",
        f"--fsize={args.fsize * 1024 * 1024}",
        "--nofile=256",
        "--core=0",
    ] + base + ["/usr/bin/python3", "/launcher.py", str(args.nproc), "--"] + cmd
    proc = subprocess.Popen(run, start_new_session=True)
    cap = args.disk * 1024 * 1024
    while proc.poll() is None:
        if dir_size(workdir) > cap:
            print(f"sandbox-run: DISK CAP {args.disk}MB exceeded in workdir; killing run",
                  file=sys.stderr)
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                proc.kill()
            proc.wait()
            return 125
        time.sleep(0.01)
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main())
