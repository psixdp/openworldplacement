# placement_tool/config.py

# ===== 采样参数 =====
SAMPLE_STEP = 500.0          # 厘米
TRACE_START_Z = 100000.0
TRACE_END_Z   = -100000.0
TRACE_CHANNEL = "VISIBILITY"
# TRACE_CHANNEL = "TRACE_TYPE_QUERY1"
TRACE_MODE = "CHANNEL"        # "OBJECTS" or "CHANNEL"
# When TRACE_MODE == "OBJECTS", list explicit ObjectTypeQuery names.
# Example: ["OBJECT_TYPE_QUERY1", "OBJECT_TYPE_QUERY2"]
TRACE_OBJECT_TYPES = []
TRACE_FALLBACK_ENABLED = True
TRACE_FALLBACK_CHANNEL = "VISIBILITY"
TRACE_TYPE_FALLBACK = "TRACE_TYPE_QUERY1"
# world_bounds: (min_x, min_y, max_x, max_y) in centimeters
DEFAULT_WORLD_BOUNDS = (-2000.0, -2000.0, 2000.0, 2000.0)

# ===== Debug =====
DEBUG_LOG = True
DEBUG_SAMPLE_LOG_COUNT = 10