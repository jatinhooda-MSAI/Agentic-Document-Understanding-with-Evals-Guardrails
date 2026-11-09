"""Engineering tables and house rules.

These are simplified house rules for a portfolio project, loosely based on common
US practice (NEC motor FLA tables, 75 C copper ampacity, small-conductor rule).
They are NOT engineering advice. Every number the quote depends on comes from here,
so the model never does arithmetic.
"""

from __future__ import annotations

# Full-load current, 3-phase induction motors (approx. NEC Table 430.250).
MOTOR_FLA: dict[int, dict[float, float]] = {
    480: {0.5: 1.1, 0.75: 1.6, 1: 2.1, 1.5: 3.0, 2: 3.4, 3: 4.8, 5: 7.6, 7.5: 11.0, 10: 14.0,
          15: 21.0, 20: 27.0, 25: 34.0, 30: 40.0},
    240: {0.5: 2.2, 0.75: 3.2, 1: 4.2, 1.5: 6.0, 2: 6.8, 3: 9.6, 5: 15.2, 7.5: 22.0, 10: 28.0,
          15: 42.0, 20: 54.0},
}

MOTOR_HP_CHOICES = {480: [1, 2, 3, 5, 7.5, 10, 15, 20, 25], 240: [1, 2, 3, 5, 7.5, 10]}

STANDARD_BREAKER_AMPS = [1, 2, 3, 5, 6, 10, 15, 20, 25, 30, 40, 50, 60, 70, 80, 100]
CONTACTOR_AMPS = [9, 12, 18, 25, 32, 40, 50, 65, 80]
OVERLOAD_RANGES = [
    (0.63, 1.0), (1.0, 1.6), (1.6, 2.5), (2.5, 4.0), (4.0, 6.0), (5.5, 8.0), (7.0, 10.0),
    (9.0, 13.0), (12.0, 18.0), (17.0, 25.0), (23.0, 32.0), (30.0, 40.0), (37.0, 50.0),
    (48.0, 65.0), (55.0, 70.0), (63.0, 80.0),
]
DISCONNECT_AMPS = [30, 60, 100, 200]
PDB_AMPS = [115, 175, 310]
VFD_HP = {480: [1, 2, 3, 5, 7.5, 10, 15, 20, 25], 240: [1, 2, 3, 5, 7.5, 10]}
TRANSFORMER_VA = [100, 150, 250, 350, 500, 750, 1000]
PS_AMPS = [2.5, 5.0, 10.0, 20.0]
FUSE_AMPS = [1, 2, 3, 4, 5, 6, 8, 10, 15, 20]

# Gauges ordered small -> large conductor.
GAUGES = ["18", "16", "14", "12", "10", "8", "6", "4", "3", "2", "1", "1/0", "2/0", "3/0"]

# Largest overcurrent device allowed to protect a conductor (house rule:
# 75 C ampacity, capped by the small-conductor rule for 14-10 AWG).
MAX_OCPD_FOR_GAUGE = {
    "18": 7, "16": 10, "14": 15, "12": 20, "10": 30, "8": 50, "6": 65, "4": 85, "3": 100,
    "2": 115, "1": 130, "1/0": 150, "2/0": 175, "3/0": 200,
}

CONTROL_AC_GAUGE = "16"
CONTROL_DC_GAUGE = "18"
TRANSFORMER_WIRE_GAUGE = "14"

# Control transformer primary / secondary fuse amps by VA (house rule).
XFMR_PRIMARY_FUSE = {480: {100: 1, 150: 1, 250: 2, 350: 2, 500: 3, 750: 4, 1000: 5},
                     240: {100: 1, 150: 2, 250: 3, 350: 4, 500: 5, 750: 8, 1000: 10}}
XFMR_SECONDARY_FUSE = {100: 2, 150: 2, 250: 3, 350: 4, 500: 5, 750: 8, 1000: 10}

# Control power load estimates (house rule).
VA_PER_CONTACTOR_COIL = 15.0
VA_PER_RELAY_COIL = 3.0
VA_PER_PILOT_LIGHT = 2.0
PS_EFFICIENCY = 0.85
DC_AMPS = {"plc_cpu": 0.5, "plc_io_module": 0.1, "relay": 0.05, "pilot_light": 0.02,
           "ethernet_switch": 0.2, "field_device": 0.05}

# Standard enclosures: (height_in, width_in, depth_in)
ENCLOSURE_SIZES = [
    (16, 12, 8), (20, 16, 8), (24, 20, 8), (30, 24, 10), (36, 30, 12), (42, 36, 12),
    (48, 36, 12), (60, 36, 16), (72, 36, 16), (72, 48, 16),
]
SUBPANEL_MARGIN_IN = 3.0     # subpanel is enclosure minus this, both directions
DUCT_WIDTH_MM = 50.8         # 2" wire duct
DEVICE_GAP_MM = 6.0
SPARE_CAPACITY = 0.20        # keep 20% of each DIN row free
DOOR_DEVICE_AREA_MM2 = 40 * 55
DOOR_USABLE_FRACTION = 0.5

# Wiring estimate (house rule)
SERVICE_LOOP_MM = 152.0       # 6" per hop for service loop and terminations
TERMINATIONS_PER_HOP = 2

# Labor and markup
LABOR_RATE_PER_HR = 95.0
MIN_PER_TERMINATION = 3.0
MIN_PER_FT_DUCT_OR_RAIL = 2.0
MIN_TEST_BASE = 45.0
MIN_TEST_PER_DEVICE = 2.0
MIN_DOCUMENTATION = 30.0
MATERIAL_MARKUP = 0.25
