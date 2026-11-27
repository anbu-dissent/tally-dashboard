"""Launcher used to build the Windows/Mac app with PyInstaller. Same as: python -m tallydash"""
import multiprocessing
import sys

from tallydash.__main__ import main

if __name__ == "__main__":
    multiprocessing.freeze_support()
    sys.exit(main())
