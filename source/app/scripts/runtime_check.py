"""Verify the CI interpreter before installing any packages."""

import platform
import sys
import sysconfig


def check():
    jit = getattr(sys, "_jit", None)
    state = (
        platform.python_version(),
        platform.machine().lower(),
        sys.implementation.name,
        sys.maxsize,
        sysconfig.get_config_var("Py_GIL_DISABLED"),
        sys._is_gil_enabled(),
        bool(jit and jit.is_available()),
        bool(jit and jit.is_enabled()),
    )
    print(
        "version, machine, implementation, maxsize, free-threaded, GIL, JIT available, enabled",
        state,
    )
    if (
        state[0] != "3.14.11"
        or state[1] not in ("amd64", "x86_64")
        or state[2:4] != ("cpython", 2**63 - 1)
        or state[4]
        or not state[5]
    ):
        raise SystemExit("Expected regular CPython x64 with GIL")


if __name__ == "__main__":
    check()
