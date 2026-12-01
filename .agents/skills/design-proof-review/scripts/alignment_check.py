# /// script
# requires-python = ">=3.11"
# dependencies = ["Pillow>=10.1"]
# ///
"""Measure the alignment relationships an alignment plan declares, and draw them over the render."""
import argparse
import json
from math import atan2, degrees
from pathlib import Path

from PIL import Image, ImageDraw

KINDS = ("same", "between", "even", "angle", "parallel")
PIXEL_KINDS = ("same", "between", "even")
OK, MISS = (40, 170, 80), (225, 40, 40)


def line_angle(p, q):
    """Undirected angle of the line through p and q in degrees, counterclockwise as seen on screen."""
    return turn(degrees(atan2(p[1] - q[1], q[0] - p[0])))


def turn(angle):
    """Fold an angle onto (-90, 90], so lines that differ by 180° compare as equal."""
    angle = (angle + 90) % 180 - 90
    return 90.0 if angle == -90 else angle + 0.0  # + 0.0 avoids printing -0.0


def measure(check, points):
    """Return (deviation, unit, summary) for one declared relationship."""
    axis = {"x": 0, "y": 1}.get(check.get("axis"))
    if "same" in check:
        values = [points[name][axis] for name in check["same"]]
        spread = max(values) - min(values)
        return spread, "px", f"spread {spread:g} px along {'xy'[axis]}"
    if "between" in check:
        a, b = (points[name][axis] for name in check["between"])
        target = (a + b) / 2 + check.get("offset", 0)
        off = points[check["point"]][axis] - target
        return abs(off), "px", f"{off:+g} px from the intended position along {'xy'[axis]}"
    if "even" in check:
        values = [points[name][axis] for name in check["even"]]
        gaps = [later - earlier for earlier, later in zip(values, values[1:])]
        return max(gaps) - min(gaps), "px", "gaps " + ", ".join(f"{gap:g}" for gap in gaps)
    if "angle" in check:
        measured = line_angle(*(points[name] for name in check["angle"]))
        off = turn(measured - check["expect"])
        return abs(off), "°", f"{measured:+.1f}° against {check['expect']:+g}°"
    first, second = (line_angle(*(points[name] for name in pair)) for pair in check["parallel"])
    off = turn(second - first)
    return abs(off), "°", f"{first:+.1f}° and {second:+.1f}°, {off:+.1f}° apart"


def is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def is_names(value, count=None, minimum=None):
    return (isinstance(value, list) and all(isinstance(name, str) for name in value)
            and (count is None or len(value) == count) and (minimum is None or len(value) >= minimum))


def check_names(check, kind):
    """Return the point names a check uses, or an error message for a malformed check."""
    value = check[kind]
    if kind == "parallel":
        if not (isinstance(value, list) and len(value) == 2 and all(is_names(pair, count=2) for pair in value)):
            return None, "parallel needs two lines, each a list of two point names"
        return [name for pair in value for name in pair], None
    if kind == "angle":
        return (value, None) if is_names(value, count=2) else (None, "angle needs a list of two point names")
    if kind == "between":
        if not (is_names(value, count=2) and isinstance(check.get("point"), str)):
            return None, "between needs a list of two point names and a point"
        return [*value, check["point"]], None
    minimum = 2 if kind == "same" else 3
    return (value, None) if is_names(value, minimum=minimum) else (None, f"{kind} needs at least {minimum} point names")


def plan_error(plan, size):
    if not isinstance(plan, dict) or not isinstance(plan.get("points"), dict) \
            or not isinstance(plan.get("checks"), list) or not plan["checks"]:
        return "The plan needs a points object and a non-empty checks list."
    points = plan["points"]
    for name, point in points.items():
        if not (isinstance(point, list) and len(point) == 2 and all(map(is_number, point))
                and 0 <= point[0] < size[0] and 0 <= point[1] < size[1]):
            return f"Point {name} must be [x, y] inside the {size[0]}×{size[1]} render."
    for check in plan["checks"]:
        kinds = [kind for kind in KINDS if kind in check] if isinstance(check, dict) else []
        if len(kinds) != 1 or not isinstance(check.get("name"), str) or not check["name"]:
            return f"Each check needs a name and exactly one of {', '.join(KINDS)}: {check}"
        kind, label = kinds[0], check["name"]
        names, error = check_names(check, kind)
        if error:
            return f"Check {label}: {error}."
        missing = [name for name in names if name not in points]
        if missing:
            return f"Check {label} refers to unknown points: {', '.join(missing)}"
        if kind in PIXEL_KINDS and check.get("axis") not in ("x", "y"):
            return f"Check {label} needs axis x or y."
        if kind == "angle" and not is_number(check.get("expect")):
            return f"Check {label} needs the expected angle in degrees."
        if not is_number(check.get("offset", 0)):
            return f"Check {label} needs a numeric offset in pixels."
        if kind in ("angle", "parallel"):
            lines = [names[:2], names[2:]] if kind == "parallel" else [names]
            if any(points[p] == points[q] for p, q in lines):
                return f"Check {label} has a line whose two points coincide, so it has no angle."
        if "tolerance" in check and not (is_number(check["tolerance"]) and check["tolerance"] >= 0):
            return f"Check {label} needs a tolerance of zero or more."
        unit_key = "tolerance_px" if kind in PIXEL_KINDS else "tolerance_deg"
        if "tolerance" not in check and not (is_number(plan.get(unit_key)) and plan[unit_key] >= 0):
            return f"State {unit_key} for this graphic, or a tolerance on check {label}; there is no default."
    return None


def draw(image, plan, results, path):
    overlay = image.convert("RGB")
    pen = ImageDraw.Draw(overlay)
    width = max(1, round(max(image.size) / 900))
    points = plan["points"]
    for number, (check, passed) in enumerate(zip(plan["checks"], results), 1):
        color = OK if passed else MISS
        if "parallel" in check:
            named = [name for pair in check["parallel"] for name in pair]
            segments = [[points[p], points[q]] for p, q in check["parallel"]]
        elif "angle" in check:
            named = check["angle"]
            segments = [[points[name] for name in named]]
        elif "between" in check:
            # A tick across the intended position, joined to where the point actually sits.
            named = [*check["between"], check["point"]]
            axis = 0 if check["axis"] == "x" else 1
            actual = points[check["point"]]
            target = list(actual)
            target[axis] = sum(points[name][axis] for name in check["between"]) / 2 + check.get("offset", 0)
            ends = [list(target), list(target)]
            ends[0][1 - axis] -= 12 * width
            ends[1][1 - axis] += 12 * width
            segments = [ends, [target, actual]]
        else:
            named = check.get("same") or check["even"]
            segments = [[points[p], points[q]] for p, q in zip(named, named[1:])]
        for start, end in segments:
            pen.line([tuple(start), tuple(end)], fill=color, width=width)
        for x, y in {tuple(points[name]) for name in named}:
            pen.ellipse([x - 3 * width, y - 3 * width, x + 3 * width, y + 3 * width], outline=color, width=width)
        if "between" in check:
            x, y = points[check["point"]]
        else:
            (x0, y0), (x1, y1) = segments[0]
            x, y = (x0 + x1) / 2, (y0 + y1) / 2
        pen.text((x + 5 * width, y - 16 * width), str(number), fill=color, font_size=14 * width)
    overlay.save(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("render", type=Path)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--overlay", type=Path, help="Write the render with every check drawn over it.")
    args = parser.parse_args()
    try:
        plan = json.loads(args.plan.read_text())
    except json.JSONDecodeError as error:
        parser.exit(2, f"The plan is not valid JSON: {error}\n")
    with Image.open(args.render) as image:
        error = plan_error(plan, image.size)
        if error:
            parser.exit(2, error + "\n")
        results = []
        for number, check in enumerate(plan["checks"], 1):
            deviation, unit, summary = measure(check, plan["points"])
            tolerance = check.get("tolerance", plan.get("tolerance_px" if unit == "px" else "tolerance_deg"))
            passed = deviation <= tolerance
            results.append(passed)
            label = f"{tolerance:g} px" if unit == "px" else f"{tolerance:g}°"
            print(f"{'ok  ' if passed else 'MISS'} {number}. {check['name']}: {summary} (tolerance {label})")
        if args.overlay:
            draw(image, plan, results, args.overlay)
    misses = results.count(False)
    print(f"{misses} of {len(results)} declared relationships outside tolerance. Open the overlay to confirm each "
          "point sits on the landmark it names; judge undeclared areas by eye.")
    raise SystemExit(1 if misses else 0)


if __name__ == "__main__":
    main()
