#!/usr/bin/env python3
"""Compatibility entry point; implementations live in hyprnerd/."""
import sys

sys.dont_write_bytecode = True
from hyprnerd.hardware import battery_status
from hyprnerd.daemon import main

if __name__ == "__main__":
    main()
