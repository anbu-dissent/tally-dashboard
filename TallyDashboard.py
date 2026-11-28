"""Launcher used to build the Windows/Mac app with PyInstaller. Same as: python -m tallydash"""
import multiprocessing
import sys


def _fatal(text):
    """The packaged app has no console: a start-up failure must be shown, not swallowed."""
    try:
        import os
        import tempfile
        with open(os.path.join(tempfile.gettempdir(), "TallyDashboard-error.log"), "a", encoding="utf-8") as f:
            f.write(text + "\n")
    except OSError:
        pass
    if sys.platform.startswith("win"):
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, text[-1500:], "Tally Dashboard could not start", 0x10)
        except Exception:  # noqa: BLE001
            pass


if __name__ == "__main__":
    multiprocessing.freeze_support()
    try:
        from tallydash.__main__ import main
        sys.exit(main())
    except SystemExit:
        raise
    except BaseException:  # noqa: BLE001
        import traceback
        _fatal(traceback.format_exc())
        sys.exit(1)
