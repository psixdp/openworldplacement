# run_in_ue.py
import sys
import importlib
import unreal

TOOL_ROOT = r"D:\PWtools\PW_WorldAutoPlacer"

if TOOL_ROOT not in sys.path:
    sys.path.append(TOOL_ROOT)

unreal.log("[PlacementTool] Python path injected")

from placement_tool import config, sampling

config = importlib.reload(config)
sampling = importlib.reload(sampling)
sampling.run()