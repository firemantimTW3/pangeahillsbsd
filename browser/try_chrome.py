#!/usr/local/bin/python3.12
# SPDX-License-Identifier: BSD-2-Clause
"""Proves the Chrome room on the real desktop: try_edge.py, which takes from this file's name that it is Google Chrome it tries.

    python3.12 actions/try_chrome.py            in Konsole, WITHOUT sudo; it asks for your password once
    python3.12 actions/try_chrome.py --window   also opens Chrome on your screen for fifteen seconds
    python3.12 actions/try_chrome.py --why      only: Chrome started in several ways, and how each ended
    python3.12 actions/try_chrome.py --trace    one start without a window, every system call written down
"""
import os, runpy

runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "try_edge.py"), run_name="__main__")
