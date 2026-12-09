"""Núcleo do 2D SprayPath: pegada do spray, planejamento do raster, G-code e simulação da deposição."""
from .footprint import SprayFootprint
from .geometry import Region
from .planner import (RasterParams, Plan, plan_raster, auto_margins, DIRECTIONS, DIRECTION_LABELS,
                      DIRECTION_ORDER)
from .gcode import MachineParams, plan_to_gcode
from .simulate import parse_gcode, deposition_map, uniformity

__version__ = "15.0"
__all__ = ["SprayFootprint", "RasterParams", "Plan", "plan_raster", "auto_margins",
           "MachineParams", "plan_to_gcode", "parse_gcode", "deposition_map", "uniformity",
           "Region", "DIRECTIONS", "DIRECTION_LABELS", "DIRECTION_ORDER"]
