#!/usr/bin/env python3
import pathlib, sys

sys.dont_write_bytecode = True
sys.path.insert(
    0, str(pathlib.Path(__file__).resolve().parents[1] / "home/.config/hypr/scripts")
)
from hyprnerd.maintenance import main

main()
