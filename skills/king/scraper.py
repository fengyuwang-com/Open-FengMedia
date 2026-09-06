#!/usr/bin/env python3
"""Wrapper: calls the real scraper.py in Search-King project"""
import sys, subprocess, os

REAL_SCRAPER = os.path.join(os.path.dirname(__file__),
    "..", "..", "..", "..", "FengProj", "Search-King", "scraper.py")
REAL_SCRAPER = os.path.normpath(REAL_SCRAPER)

if not os.path.exists(REAL_SCRAPER):
    # Try from sibling FengProj directories (typical layout)
    REAL_SCRAPER = os.path.join(os.path.dirname(__file__),
        "..", "..", "..", "..", "FengProj", "Search-King", "scraper.py")
    REAL_SCRAPER = os.path.normpath(REAL_SCRAPER)
    if not os.path.exists(REAL_SCRAPER):
        REAL_SCRAPER = "scraper.py"  # hope on PATH

sys.exit(subprocess.call([sys.executable, REAL_SCRAPER] + sys.argv[1:]))
