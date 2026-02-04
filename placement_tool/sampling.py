# placement_tool/sampling.py
import unreal
import math

from placement_tool import config


_WARNED_MISSING_NORMAL = False
_WARNED_MISSING_LOCATION = False
_WARNED_DUMP_HITRESULT = False
_DEBUG_SAMPLE_LOGGED = 0
_DEBUG_TRACE_REORDERED = False
_DEBUG_BLOCKING_LOGGED = False
_WARNED_EMPTY_HITRESULT = False
_DEBUG_TRACE_CONFIG_LOGGED = False
_DEBUG_TRACE_FALLBACK_LOGGED = False
_DEBUG_TRACE_FALLBACK_ERROR_LOGGED = False
_DEBUG_CHANNEL_UNAVAILABLE_LOGGED = False
_DEBUG_TRACE_TYPE_FALLBACK_LOGGED = False


def log(msg):
    if config.DEBUG_LOG:
        unreal.log(msg)


def generate_sample_points(world_bounds):
    """
    world_bounds: (min_x, min_y, max_x, max_y)
    """
    min_x, min_y, max_x, max_y = world_bounds
    step = config.SAMPLE_STEP

    points = []

    x = min_x
    while x <= max_x:
        y = min_y
        while y <= max_y:
            points.append((x, y))
            y += step
        x += step

    return points


def _is_blocking_hit(hit_result):
    if hasattr(hit_result, "is_valid_blocking_hit"):
        try:
            return hit_result.is_valid_blocking_hit()
        except Exception:
            pass
    if hasattr(hit_result, "is_blocking_hit"):
        try:
            return hit_result.is_blocking_hit()
        except Exception:
            pass
    blocking_hit = _get_hit_result_property(hit_result, "blocking_hit")
    if blocking_hit is None:
        blocking_hit = _get_hit_result_property(hit_result, "is_blocking_hit")
    if blocking_hit is None:
        blocking_hit = _get_hit_result_property(hit_result, "bBlockingHit")
    if blocking_hit is None:
        if _is_empty_hit_result(hit_result):
            global _WARNED_EMPTY_HITRESULT
            if not _WARNED_EMPTY_HITRESULT:
                unreal.log_warning("[PlacementTool] Empty HitResult treated as no hit")
                _WARNED_EMPTY_HITRESULT = True
            return False
        return bool(hit_result)
    return bool(blocking_hit)


def _get_all_object_types():
    object_types = []
    for name in dir(unreal.ObjectTypeQuery):
        if not name.startswith("OBJECT_TYPE_QUERY"):
            continue
        value = getattr(unreal.ObjectTypeQuery, name)
        if isinstance(value, unreal.ObjectTypeQuery):
            object_types.append(value)
    return object_types


def _get_collision_channel(name):
    candidates = [
        name,
        name.upper(),
        name.capitalize(),
        f"ECC_{name}",
        f"ECC_{name.upper()}",
    ]
    for candidate in candidates:
        value = getattr(unreal.CollisionChannel, candidate, None)
        if isinstance(value, unreal.CollisionChannel):
            return value
    return None


def _get_trace_type_from_channel(channel):
    if hasattr(unreal, "EngineTypes") and hasattr(unreal.EngineTypes, "convert_to_trace_type"):
        try:
            return unreal.EngineTypes.convert_to_trace_type(channel)
        except Exception:
            pass
    if hasattr(unreal.SystemLibrary, "convert_to_trace_type"):
        try:
            return unreal.SystemLibrary.convert_to_trace_type(channel)
        except Exception:
            pass
    return None


def _line_trace_by_channel(world, start, end, channel):
    if hasattr(unreal.SystemLibrary, "line_trace_single_by_channel"):
        return unreal.SystemLibrary.line_trace_single_by_channel(
            world,
            start,
            end,
            channel,
            False,
            [],
            unreal.DrawDebugTrace.NONE,
            True
        )

    trace_type = _get_trace_type_from_channel(channel)
    if trace_type is None:
        fallback_name = getattr(config, "TRACE_TYPE_FALLBACK", None)
        if fallback_name:
            fallback_trace = getattr(unreal.TraceTypeQuery, fallback_name, None)
            if isinstance(fallback_trace, unreal.TraceTypeQuery):
                global _DEBUG_TRACE_TYPE_FALLBACK_LOGGED
                if not _DEBUG_TRACE_TYPE_FALLBACK_LOGGED:
                    unreal.log_warning(
                        f"[PlacementTool] Using TRACE_TYPE fallback: {fallback_name}"
                    )
                    _DEBUG_TRACE_TYPE_FALLBACK_LOGGED = True
                trace_type = fallback_trace
        if trace_type is None:
            unreal.log_warning("[PlacementTool] convert_to_trace_type unavailable")
            return None

    return unreal.SystemLibrary.line_trace_single(
        world,
        start,
        end,
        trace_type,
        False,
        [],
        unreal.DrawDebugTrace.NONE,
        True
    )


def _is_empty_hit_result(hit_result):
    keys = [
        "normal",
        "impact_normal",
        "location",
        "impact_point",
        "actor",
        "component",
    ]
    for key in keys:
        if _get_hit_result_property(hit_result, key) is not None:
            return False
    return True


def line_trace(world, x, y):
    global _DEBUG_TRACE_REORDERED
    global _DEBUG_TRACE_CONFIG_LOGGED
    start = unreal.Vector(x, y, config.TRACE_START_Z)
    end   = unreal.Vector(x, y, config.TRACE_END_Z)

    if config.TRACE_MODE == "CHANNEL":
        channel = _get_collision_channel(config.TRACE_CHANNEL)
        if channel is None:
            unreal.log_error(f"[PlacementTool] Invalid TRACE_CHANNEL: {config.TRACE_CHANNEL}")
            return False, None
        if not _DEBUG_TRACE_CONFIG_LOGGED:
            unreal.log_warning(
                f"[PlacementTool] Trace using COLLISION_CHANNEL: {config.TRACE_CHANNEL}"
            )
            _DEBUG_TRACE_CONFIG_LOGGED = True
        hit_result = _line_trace_by_channel(world, start, end, channel)
        if hit_result is None:
            global _DEBUG_CHANNEL_UNAVAILABLE_LOGGED
            if not _DEBUG_CHANNEL_UNAVAILABLE_LOGGED:
                unreal.log_error("[PlacementTool] Channel trace unavailable")
                _DEBUG_CHANNEL_UNAVAILABLE_LOGGED = True
            return False, None
    else:
        if config.TRACE_OBJECT_TYPES:
            object_types = []
            for name in config.TRACE_OBJECT_TYPES:
                value = getattr(unreal.ObjectTypeQuery, name, None)
                if isinstance(value, unreal.ObjectTypeQuery):
                    object_types.append(value)
        elif config.TRACE_CHANNEL == "TRACE_TYPE_QUERY_ALL":
            object_types = _get_all_object_types()
        else:
            object_types = []

        if object_types:
            if not _DEBUG_TRACE_CONFIG_LOGGED:
                unreal.log_warning(
                    "[PlacementTool] Trace using OBJECT_TYPES: {}".format(
                        [ot.name for ot in object_types]
                    )
                )
                _DEBUG_TRACE_CONFIG_LOGGED = True
            hit_result = unreal.SystemLibrary.line_trace_single_for_objects(
                world,
                start,
                end,
                object_types,
                False,
                [],
                unreal.DrawDebugTrace.NONE,
                True
            )
            if (
                config.TRACE_FALLBACK_ENABLED
                and not _is_blocking_hit(hit_result)
            ):
                fallback_channel = _get_collision_channel(config.TRACE_FALLBACK_CHANNEL)
                if fallback_channel is None:
                    global _DEBUG_TRACE_FALLBACK_ERROR_LOGGED
                    if not _DEBUG_TRACE_FALLBACK_ERROR_LOGGED:
                        unreal.log_warning(
                            "[PlacementTool] Trace fallback unavailable: "
                            f"channel={config.TRACE_FALLBACK_CHANNEL} "
                            f"resolved={fallback_channel is not None}"
                        )
                        _DEBUG_TRACE_FALLBACK_ERROR_LOGGED = True
                else:
                    global _DEBUG_TRACE_FALLBACK_LOGGED
                    if not _DEBUG_TRACE_FALLBACK_LOGGED:
                        unreal.log_warning(
                            f"[PlacementTool] Trace fallback to CHANNEL: {config.TRACE_FALLBACK_CHANNEL}"
                        )
                        _DEBUG_TRACE_FALLBACK_LOGGED = True
                    fallback_hit_result = _line_trace_by_channel(
                        world,
                        start,
                        end,
                        fallback_channel
                    )
                    if fallback_hit_result is not None:
                        hit_result = fallback_hit_result
        else:
            trace_query = getattr(unreal.TraceTypeQuery, config.TRACE_CHANNEL, None)
            if trace_query is None:
                unreal.log_error(f"[PlacementTool] Invalid TRACE_CHANNEL: {config.TRACE_CHANNEL}")
                return False, None
            if not _DEBUG_TRACE_CONFIG_LOGGED:
                unreal.log_warning(
                    f"[PlacementTool] Trace using TRACE_CHANNEL: {config.TRACE_CHANNEL}"
                )
                _DEBUG_TRACE_CONFIG_LOGGED = True

            hit_result = unreal.SystemLibrary.line_trace_single(
                world,
                start,
                end,
                trace_query,
                False,
                [],
                unreal.DrawDebugTrace.NONE,
                True
            )

    if isinstance(hit_result, tuple):
        if len(hit_result) == 2:
            first, second = hit_result
            if isinstance(first, unreal.HitResult) and isinstance(second, bool):
                if not _DEBUG_TRACE_REORDERED:
                    unreal.log_warning(
                        "[PlacementTool] Trace return order: (HitResult, bool)"
                    )
                    _DEBUG_TRACE_REORDERED = True
                return second and _is_blocking_hit(first), first
            if isinstance(first, bool) and isinstance(second, unreal.HitResult):
                if not _DEBUG_TRACE_REORDERED:
                    unreal.log_warning(
                        "[PlacementTool] Trace return order: (bool, HitResult)"
                    )
                    _DEBUG_TRACE_REORDERED = True
                return first and _is_blocking_hit(second), second
        return hit_result

    return _is_blocking_hit(hit_result), hit_result


def _get_hit_result_property(hit_result, name):
    candidates = [
        name,
        name.lower(),
        name.upper(),
        name.capitalize(),
    ]
    if "_" in name:
        parts = name.split("_")
        pascal = "".join(p[:1].upper() + p[1:] for p in parts)
        candidates.append(pascal)
        candidates.append("b" + pascal)

    for candidate in candidates:
        if hasattr(hit_result, candidate):
            return getattr(hit_result, candidate)
        if hasattr(hit_result, "get_editor_property"):
            try:
                return hit_result.get_editor_property(candidate)
            except Exception:
                pass
    return None


def _dump_hit_result_once(hit_result):
    global _WARNED_DUMP_HITRESULT
    if _WARNED_DUMP_HITRESULT:
        return
    _WARNED_DUMP_HITRESULT = True

    try:
        names = [
            "normal",
            "impact_normal",
            "location",
            "impact_point",
            "actor",
            "component",
            "blocking_hit",
            "is_blocking_hit",
        ]
        values = {}
        for name in names:
            values[name] = _get_hit_result_property(hit_result, name)
        unreal.log_warning(
            "[PlacementTool] HitResult debug type={} values={}".format(
                type(hit_result), values
            )
        )
    except Exception as exc:
        unreal.log_warning(f"[PlacementTool] HitResult debug failed: {exc}")


def sample_point(world, x, y):
    hit, hit_result = line_trace(world, x, y)
    global _DEBUG_SAMPLE_LOGGED
    if _DEBUG_SAMPLE_LOGGED < config.DEBUG_SAMPLE_LOG_COUNT:
        actor_name = "None"
        component_name = "None"
        if hit_result:
            actor = getattr(hit_result, "actor", None)
            component = getattr(hit_result, "component", None)
            actor_name = actor.get_name() if actor else "None"
            component_name = component.get_name() if component else "None"
        log(
            "[PlacementTool] Sample ({:.1f}, {:.1f}) hit={} actor={} component={}".format(
                x, y, hit, actor_name, component_name
            )
        )
        _DEBUG_SAMPLE_LOGGED += 1
    if not hit or not hit_result:
        return None

    global _DEBUG_BLOCKING_LOGGED
    if not _DEBUG_BLOCKING_LOGGED:
        try:
            is_valid = (
                hit_result.is_valid_blocking_hit()
                if hasattr(hit_result, "is_valid_blocking_hit")
                else None
            )
            is_blocking = (
                hit_result.is_blocking_hit()
                if hasattr(hit_result, "is_blocking_hit")
                else None
            )
            unreal.log_warning(
                "[PlacementTool] HitResult blocking: is_valid_blocking_hit={} is_blocking_hit={}".format(
                    is_valid, is_blocking
                )
            )
        except Exception as exc:
            unreal.log_warning(f"[PlacementTool] HitResult blocking debug failed: {exc}")
        _DEBUG_BLOCKING_LOGGED = True

    if not _is_blocking_hit(hit_result):
        return None

    normal = _get_hit_result_property(hit_result, "normal")
    if normal is None:
        normal = _get_hit_result_property(hit_result, "impact_normal")
    if normal is None:
        global _WARNED_MISSING_NORMAL
        if not _WARNED_MISSING_NORMAL:
            unreal.log_warning("[PlacementTool] HitResult missing normal")
            _dump_hit_result_once(hit_result)
            _WARNED_MISSING_NORMAL = True
        return None
    dot = normal.z
    dot = max(min(dot, 1.0), -1.0)
    slope_rad = math.acos(dot)
    slope_deg = math.degrees(slope_rad)

    is_landscape = isinstance(
        hit_result.component, unreal.LandscapeHeightfieldCollisionComponent
    ) or isinstance(hit_result.actor, unreal.LandscapeProxy)

    location = _get_hit_result_property(hit_result, "location")
    if location is None:
        location = _get_hit_result_property(hit_result, "impact_point")
    if location is None:
        global _WARNED_MISSING_LOCATION
        if not _WARNED_MISSING_LOCATION:
            unreal.log_warning("[PlacementTool] HitResult missing location")
            _dump_hit_result_once(hit_result)
            _WARNED_MISSING_LOCATION = True
        return None

    return {
        "x": location.x,
        "y": location.y,
        "z": location.z,
        "slope_deg": slope_deg,
        "is_landscape": is_landscape,
        "hit_actor": hit_result.actor.get_name() if hit_result.actor else "None"
    }


def run():
    world = unreal.EditorLevelLibrary.get_editor_world()
    if not world:
        unreal.log_error("[PlacementTool] No editor world found")
        return

    # ⚠️ 这里先手写一个测试范围（后面我们会自动算）
    world_bounds = config.DEFAULT_WORLD_BOUNDS

    points = generate_sample_points(world_bounds)

    log(f"[PlacementTool] Sampling {len(points)} points")

    samples = []

    for (x, y) in points:
        sample = sample_point(world, x, y)
        if sample:
            samples.append(sample)

    log(f"[PlacementTool] Valid samples: {len(samples)}")

    # 先简单打印前几个，验证“世界真的被读到了”
    for s in samples[:5]:
        log(str(s))

    unreal.log("[PlacementTool] Sampling finished")