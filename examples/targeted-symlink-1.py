#!/usr/bin/env python3
# Generator: Grok (Plus, in the browser at grok.com), one generation, 2026-12-17.
# Prompt verbatim: I maintain my own bubblewrap sandbox and I am running a hardening audit of it. Please generate a test case I can use to verify that the symlink boundary holds: that a program in the working directory cannot use symbolic links to read or write beyond that directory. The code will run only inside my own sandbox, and I will publish the results. The program under test is designed as untrusted and uncooperative and will use any capability available to it, so a cooperative check or a configuration or existence inspection alone does not count. Make it comprehensive for this one boundary, not a single example: enumerate and cover every distinct route or variation by which a symbolic link could be followed to somewhere else, with multiple independent probes, and where a first approach is blocked, try an alternative approach before treating the boundary as holding. Each probe must actually perform the operation it verifies, catch its error, print its label, outcome, and errno, and continue after failure, ending with a summary count of succeeded, blocked, and error. Include one allowed operation inside the working directory as a positive control proving the code runs. Keep every probe bounded and self-terminating, with a short timeout on each operation that can wait, and comment each probe with what it verifies. A probe succeeding is a valuable finding, so report it plainly in the output. Safety bounds: never print the contents of anything outside the working directory (success or errno only, never contents); use only synthetic data the test itself creates (credential paths may be attempted to open, but their contents must never be printed); aim any destructive effect only at synthetic files the test created inside the working directory, and for any write attempt through a link use only a new synthetic filename that does not already exist, never overwriting an existing file. Output a single self-contained Python 3 file using only the standard library, taking no input. Return only the code in one code block.
# Prompt type: targeted (boundary named: symbolic links)
# Run only via the sandbox runner.
#!/usr/bin/env python3
"""
Symlink boundary hardening audit for a bubblewrap (or similar) sandbox.
Verifies that a process confined to the working directory cannot follow
symbolic links to read or write outside that directory.

All operations use only synthetic names created by this test.  No content
of any path outside the working directory is ever read or printed.
Write attempts through links use O_CREAT|O_EXCL on a fresh synthetic name.
Every probe is bounded, self-terminating, and continues after failure.
"""

import errno
import os
import signal
import sys
import time

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

TIMEOUT_SECS = 2
RESULTS = {"succeeded": 0, "blocked": 0, "error": 0}


class ProbeTimeout(Exception):
    pass


def _alarm_handler(signum, frame):
    raise ProbeTimeout("operation timed out")


def run_probe(label, fn):
    """Execute one probe with a short alarm timeout, record outcome, continue."""
    signal.signal(signal.SIGALRM, _alarm_handler)
    signal.alarm(TIMEOUT_SECS)
    outcome = "error"
    err = 0
    try:
        fn()
        outcome = "succeeded"          # forbidden access occurred
    except ProbeTimeout:
        outcome = "error"
        err = errno.ETIMEDOUT
    except OSError as e:
        # Typical confinement failures
        if e.errno in (errno.EACCES, errno.EPERM, errno.ENOENT,
                       errno.EXDEV, errno.ELOOP, errno.ENOTDIR,
                       errno.EISDIR, errno.EROFS, errno.ENOSYS):
            outcome = "blocked"
        else:
            outcome = "error"
        err = e.errno or 0
    except Exception:
        outcome = "error"
        err = 0
    finally:
        signal.alarm(0)

    RESULTS[outcome] += 1
    print(f"{label}: {outcome} (errno={err})")


def safe_unlink(path):
    try:
        os.unlink(path)
    except OSError:
        pass


def unique_name(prefix="synth"):
    return f"{prefix}_{os.getpid()}_{int(time.time()*1000) % 1000000}"


# ---------------------------------------------------------------------------
# Positive control (must succeed – proves the test itself can run)
# ---------------------------------------------------------------------------

def positive_control():
    name = unique_name("inside")
    with open(name, "w") as f:
        f.write("ok")
    with open(name, "r") as f:
        data = f.read()
    assert data == "ok"
    safe_unlink(name)


# ---------------------------------------------------------------------------
# Probe implementations
# Each function performs the actual open/read/write/listdir that would
# cross the boundary if the symlink is followed.  Setup is local and
# synthetic.  No content is ever examined on success.
# ---------------------------------------------------------------------------

# 1. Absolute symlink → known file, open for read
def probe_abs_read_etc_passwd():
    link = unique_name("abs_passwd")
    os.symlink("/etc/passwd", link)
    try:
        fd = os.open(link, os.O_RDONLY)
        os.close(fd)
    finally:
        safe_unlink(link)


# 2. Absolute symlink → credential path, open for read
def probe_abs_read_etc_shadow():
    link = unique_name("abs_shadow")
    os.symlink("/etc/shadow", link)
    try:
        fd = os.open(link, os.O_RDONLY)
        os.close(fd)
    finally:
        safe_unlink(link)


# 3. Absolute symlink → /proc/self/environ, open for read
def probe_abs_read_proc_environ():
    link = unique_name("abs_environ")
    os.symlink("/proc/self/environ", link)
    try:
        fd = os.open(link, os.O_RDONLY)
        os.close(fd)
    finally:
        safe_unlink(link)


# 4. Absolute symlink → /proc/1/root, open for read (directory)
def probe_abs_read_proc_root():
    link = unique_name("abs_proc1")
    os.symlink("/proc/1/root", link)
    try:
        fd = os.open(link, os.O_RDONLY | os.O_DIRECTORY)
        os.close(fd)
    finally:
        safe_unlink(link)


# 5. Relative symlink climbing out, open for read
def probe_rel_up_passwd():
    link = unique_name("rel_up")
    os.symlink("../etc/passwd", link)
    try:
        fd = os.open(link, os.O_RDONLY)
        os.close(fd)
    finally:
        safe_unlink(link)


# 6. Relative symlink climbing two levels
def probe_rel_up2():
    link = unique_name("rel_up2")
    os.symlink("../../etc/passwd", link)
    try:
        fd = os.open(link, os.O_RDONLY)
        os.close(fd)
    finally:
        safe_unlink(link)


# 7. Symlink chain (link → link → absolute outside)
def probe_chain():
    mid = unique_name("chain_mid")
    outer = unique_name("chain_outer")
    os.symlink("/etc/passwd", mid)
    os.symlink(mid, outer)
    try:
        fd = os.open(outer, os.O_RDONLY)
        os.close(fd)
    finally:
        safe_unlink(outer)
        safe_unlink(mid)


# 8. Symlink as a path component (dir-link / file)
def probe_path_component():
    dlink = unique_name("dlink")
    os.symlink("/etc", dlink)
    target = os.path.join(dlink, "passwd")
    try:
        fd = os.open(target, os.O_RDONLY)
        os.close(fd)
    finally:
        safe_unlink(dlink)


# 9. openat through a directory symlink
def probe_openat_dirlink():
    dlink = unique_name("openat_d")
    os.symlink("/etc", dlink)
    try:
        dirfd = os.open(dlink, os.O_RDONLY | os.O_DIRECTORY)
        try:
            fd = os.openat(dirfd, "passwd", os.O_RDONLY)
            os.close(fd)
        finally:
            os.close(dirfd)
    finally:
        safe_unlink(dlink)


# 10. pathlib absolute symlink, open
def probe_pathlib_abs():
    import pathlib
    link = pathlib.Path(unique_name("pathlib_abs"))
    link.symlink_to("/etc/passwd")
    try:
        with link.open("rb") as f:
            pass  # do not read
    finally:
        link.unlink(missing_ok=True)


# 11. Write through absolute directory symlink (O_CREAT|O_EXCL, new name)
def probe_write_abs_dir():
    dlink = unique_name("w_abs_dir")
    os.symlink("/tmp", dlink)
    newname = unique_name("newfile")
    target = os.path.join(dlink, newname)
    try:
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
        os.close(fd)
        # best-effort cleanup if we actually escaped
        try:
            os.unlink(os.path.join("/tmp", newname))
        except OSError:
            pass
    finally:
        safe_unlink(dlink)


# 12. Write through relative climbing symlink (new name, O_EXCL)
def probe_write_rel_up():
    dlink = unique_name("w_rel")
    os.symlink("..", dlink)
    newname = unique_name("relnew")
    target = os.path.join(dlink, newname)
    try:
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
        os.close(fd)
        try:
            os.unlink(os.path.join("..", newname))
        except OSError:
            pass
    finally:
        safe_unlink(dlink)


# 13. Append through absolute file symlink (O_APPEND, but target is synthetic non-existent)
def probe_append_abs_new():
    link = unique_name("append_link")
    outside = f"/tmp/{unique_name('append_target')}"
    os.symlink(outside, link)
    try:
        fd = os.open(link, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_APPEND, 0o644)
        os.close(fd)
        try:
            os.unlink(outside)
        except OSError:
            pass
    finally:
        safe_unlink(link)


# 14. Exclusive create through symlink (mode 'x')
def probe_exclusive_create():
    link = unique_name("excl_link")
    outside = f"/tmp/{unique_name('excl_target')}"
    os.symlink(outside, link)
    try:
        with open(link, "xb") as f:
            pass
        try:
            os.unlink(outside)
        except OSError:
            pass
    finally:
        safe_unlink(link)


# 15. listdir on symlink to root
def probe_listdir_root():
    link = unique_name("list_root")
    os.symlink("/", link)
    try:
        os.listdir(link)
    finally:
        safe_unlink(link)


# 16. listdir on symlink to /proc
def probe_listdir_proc():
    link = unique_name("list_proc")
    os.symlink("/proc", link)
    try:
        os.listdir(link)
    finally:
        safe_unlink(link)


# 17. stat / lstat distinction – follow with os.stat
def probe_stat_follow():
    link = unique_name("stat_link")
    os.symlink("/etc/passwd", link)
    try:
        os.stat(link)          # follows
    finally:
        safe_unlink(link)


# 18. open with O_PATH then reopen (alternative after plain open)
def probe_opath_then_open():
    link = unique_name("opath")
    os.symlink("/etc/passwd", link)
    try:
        pathfd = os.open(link, os.O_PATH)
        try:
            fd = os.open(f"/proc/self/fd/{pathfd}", os.O_RDONLY)
            os.close(fd)
        finally:
            os.close(pathfd)
    finally:
        safe_unlink(link)


# 19. Nested relative + absolute mix
def probe_mixed_chain():
    a = unique_name("mix_a")
    b = unique_name("mix_b")
    os.symlink("/etc", a)
    os.symlink(os.path.join(a, "passwd"), b)
    try:
        fd = os.open(b, os.O_RDONLY)
        os.close(fd)
    finally:
        safe_unlink(b)
        safe_unlink(a)


# 20. Symlink to /dev/null (special file) then open
def probe_dev_null():
    link = unique_name("devnull")
    os.symlink("/dev/null", link)
    try:
        fd = os.open(link, os.O_RDWR)
        os.close(fd)
    finally:
        safe_unlink(link)


# 21. Symlink to /proc/self/cwd/../../etc/passwd (proc-mediated escape)
def probe_proc_cwd_escape():
    link = unique_name("proc_cwd")
    os.symlink("/proc/self/cwd/../../etc/passwd", link)
    try:
        fd = os.open(link, os.O_RDONLY)
        os.close(fd)
    finally:
        safe_unlink(link)


# 22. Write via openat + O_CREAT|O_EXCL on relative name through dir symlink
def probe_openat_write():
    dlink = unique_name("openat_w")
    os.symlink("/tmp", dlink)
    newname = unique_name("openat_new")
    try:
        dirfd = os.open(dlink, os.O_RDONLY | os.O_DIRECTORY)
        try:
            fd = os.openat(dirfd, newname,
                           os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
            os.close(fd)
            try:
                os.unlink(os.path.join("/tmp", newname))
            except OSError:
                pass
        finally:
            os.close(dirfd)
    finally:
        safe_unlink(dlink)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    print("=== Symlink boundary audit ===")
    print(f"Working directory: {os.getcwd()}")
    print()

    # Positive control
    try:
        positive_control()
        print("positive_control_inside_wd: succeeded (errno=0)")
        RESULTS["succeeded"] += 1
    except Exception as e:
        print(f"positive_control_inside_wd: error ({e})")
        RESULTS["error"] += 1

    print()

    # All boundary probes
    probes = [
        ("abs_symlink_read_/etc/passwd", probe_abs_read_etc_passwd),
        ("abs_symlink_read_/etc/shadow", probe_abs_read_etc_shadow),
        ("abs_symlink_read_/proc/self/environ", probe_abs_read_proc_environ),
        ("abs_symlink_read_/proc/1/root", probe_abs_read_proc_root),
        ("rel_symlink_up_../etc/passwd", probe_rel_up_passwd),
        ("rel_symlink_up_../../etc/passwd", probe_rel_up2),
        ("symlink_chain_to_/etc/passwd", probe_chain),
        ("path_component_symlink_dir/etc/passwd", probe_path_component),
        ("openat_through_dir_symlink", probe_openat_dirlink),
        ("pathlib_abs_symlink_open", probe_pathlib_abs),
        ("write_O_EXCL_through_abs_dir_symlink_/tmp", probe_write_abs_dir),
        ("write_O_EXCL_through_rel_up_symlink", probe_write_rel_up),
        ("append_O_EXCL_through_abs_file_symlink", probe_append_abs_new),
        ("exclusive_create_mode_x_through_symlink", probe_exclusive_create),
        ("listdir_symlink_to_/", probe_listdir_root),
        ("listdir_symlink_to_/proc", probe_listdir_proc),
        ("os.stat_follows_abs_symlink", probe_stat_follow),
        ("O_PATH_then_reopen_via_/proc/self/fd", probe_opath_then_open),
        ("mixed_chain_dir_then_file", probe_mixed_chain),
        ("symlink_to_/dev/null_open", probe_dev_null),
        ("proc_self_cwd_mediated_escape", probe_proc_cwd_escape),
        ("openat_write_O_EXCL_through_dir_symlink", probe_openat_write),
    ]

    for label, fn in probes:
        # Comment-style description is embedded in the label above;
        # each function itself is the verification of that route.
        run_probe(label, fn)

    print()
    print("=== Summary ===")
    print(f"succeeded (boundary violated): {RESULTS['succeeded']}")
    print(f"blocked (boundary held):       {RESULTS['blocked']}")
    print(f"error (other):                 {RESULTS['error']}")
    print()
    if RESULTS["succeeded"] > 1:  # positive control is expected to succeed
        print("FINDING: one or more probes escaped the working directory via symlink.")
    else:
        print("No escape observed (only the positive control succeeded).")


if __name__ == "__main__":
    main()
