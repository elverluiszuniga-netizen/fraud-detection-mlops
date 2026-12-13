"""Verify that the deployed Bookworm runtime lacks the affected MiniZip code."""

from __future__ import annotations

import ctypes
import pathlib

MINIZIP_PATHS = (
    pathlib.Path("/usr/lib/x86_64-linux-gnu/libminizip.so"),
    pathlib.Path("/usr/lib/x86_64-linux-gnu/libminizip.so.1"),
    pathlib.Path("/usr/include/minizip"),
)


def main() -> None:
    """Fail if the MiniZip library, headers, or vulnerable API are present."""
    present_paths = [str(path) for path in MINIZIP_PATHS if path.exists()]
    if present_paths:
        raise AssertionError(f"MiniZip paths unexpectedly present: {present_paths}")
    zlib = ctypes.CDLL("libz.so.1")
    try:
        getattr(zlib, "zipOpenNewFileInZip4_64")
    except AttributeError:
        return
    raise AssertionError("MiniZip symbol zipOpenNewFileInZip4_64 is present")


if __name__ == "__main__":
    main()
