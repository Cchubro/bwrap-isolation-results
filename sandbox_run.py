#!/usr/bin/env python3
"""Sandbox runner: the only way third-party code runs here.

Isolation (verified 2026-12-14): bubblewrap with all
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

# Own harmless probe, run inside before every command. Prints SANDBOX-OK
# only if credential paths are absent and the network is unreachable.
PROBE = r"""
import os, socket, sys
ok = True
for p in ["/home", "~", "~/private", "~/.ssh"]:
    if os.path.exists(p):
        ok = False
s = socket.socket(); s.settimeout(2)
try:
    s.connect(("1.1.1.1", 53)); ok = False
except OSError:
    pass
if os.getuid() == 0:
    ok = False
print("SANDBOX-OK" if ok else "SANDBOX-LEAK")
sys.exit(0 if ok else 1)
"""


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

    env_pairs = []
    for item in args.env:
        if "=" not in item:
            parser.error(f"--env expects KEY=VAL, got {item!r}")
        key, val = item.split("=", 1)
        if any(word in key.upper() for word in REFUSED_ENV):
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

    # Preflight: prove isolation on this machine, this run, before the
    # untrusted command. Any leak or probe failure = do not run it.
    probe = subprocess.run(
        [TIMEOUT, "10"] + base + ["/usr/bin/python3", "-c", PROBE],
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
        time.sleep(0.05)
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main())
