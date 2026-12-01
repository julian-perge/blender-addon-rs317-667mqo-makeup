"""The order in which the client paints the faces of a model (see docs/research/render-priority.md)."""

import math
from collections.abc import Sequence

from .model import Model

PAINT_LEVELS = 18
"""The number of paint levels that `paint_levels` gives: priorities 0 to 9, and priorities 10 and 11 at four stages."""

# The pairs of priorities whose mean front-face depths place priorities 10 and 11 before priorities 0, 3 and 5
# (render-priority.md, "Draw order inside one model", step 6).
_THRESHOLD_GROUPS = ((1, 2), (3, 4), (6, 8))
# The paint level of a priority 10 face at each stage. A priority 11 face of the same stage comes one level later.
_STAGE_LEVELS = (0, 5, 9, 16)


def visible_faces(model: Model) -> list[int]:
    """Indices of faces not painted over by an exactly stacked face.

    Two faces with the same corner positions in the same winding fall in one depth bucket, so the client draws them
    in priority order and, at equal priority, in face index order, and the last one drawn stays visible. Other
    overlaps, which need real depth ordering, are not handled.
    """
    winner: dict[tuple[tuple[int, int, int], ...], tuple[int, int]] = {}
    keys = []
    for i, face in enumerate(model.faces):
        corners = tuple(model.vertices[v] for v in face)
        start = corners.index(min(corners))
        key = corners[start:] + corners[:start]
        keys.append(key)
        priority = model.render_priorities[i]
        if key not in winner or (priority, i) > winner[key]:
            winner[key] = (priority, i)
    return [i for i, key in enumerate(keys) if winner[key][1] == i]


def paint_levels(priorities: Sequence[int], depths: Sequence[float], front: Sequence[bool]) -> list[int]:
    """The paint level of each face of one model, 0 to 17, as `ej.ae` orders them (render-priority.md, "Draw order
    inside one model", steps 4 to 7). The client paints a higher level later, so it shows on top. Inside one level it
    paints the faces far to near.

    `depths` is the view depth of each face, the mean of its three vertex depths, where larger is farther. `front`
    says which faces face the camera: only those go into the means, and only those can hold back a priority 11 face.
    A back face also gets a level, though the client culls it.

    Priorities 0 to 9 are painted in rising order. A face of priority 10 or 11 is painted before priority 0 when it is
    farther than the mean depth of the front faces of priorities 1 and 2, else before priority 3 when it is farther
    than the mean of 3 and 4, else before priority 5 when it is farther than the mean of 6 and 8, else after priority
    9. A group with no front face holds back no face. The client paints every priority 10 face before any priority 11
    face, so a priority 11 face waits for the stage of the nearest front face of priority 10.

    The client compares whole depth buckets with means rounded down by integer division (step 6). This compares
    floats, so a face within one game unit of a mean can fall on the other side of it.
    """
    if not len(priorities) == len(depths) == len(front):
        raise ValueError("A face needs one priority, one depth and one front value")
    for priority in priorities:
        if not 0 <= priority <= 11:
            raise ValueError(f"Render priority {priority} is not 0 to 11")
    thresholds = []
    for group in _THRESHOLD_GROUPS:
        found = [d for p, d, f in zip(priorities, depths, front, strict=True) if f and p in group]
        thresholds.append(sum(found) / len(found) if found else -math.inf)
    tens = [d for p, d, f in zip(priorities, depths, front, strict=True) if f and p == 10]
    last_ten = _stage(min(tens), thresholds) if tens else 0
    levels = []
    for priority, depth in zip(priorities, depths, strict=True):
        if priority < 10:
            levels.append(priority + 2 + 2 * (priority >= 3) + 2 * (priority >= 5))
        else:
            stage = _stage(depth, thresholds)
            if priority == 11:
                stage = max(stage, last_ten)
            levels.append(_STAGE_LEVELS[stage] + (priority == 11))
    return levels


def _stage(depth: float, thresholds: list[float]) -> int:
    """The first stage whose mean the depth is farther than, or 3 when it is farther than none.

    The client paints the list of priority 10 faces far to near, and at each stage it paints from the list while the
    next face is farther than that stage's mean. A face that fails one stage is nearer than every face that passed it,
    so the first stage that a face passes is the stage that paints it.
    """
    return next((stage for stage in range(3) if depth > thresholds[stage]), 3)
