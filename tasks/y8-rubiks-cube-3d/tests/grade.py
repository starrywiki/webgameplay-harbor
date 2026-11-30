"""Independent reproduction of CubeRubik.TestWin / TestWinOne (Unity 2017)."""

import math


class EvidenceError(RuntimeError):
    pass


def group_solved(points):
    # Native Ocf: FloorToInt(float32(position * 8)), sentinel -1 per axis,
    # then OR across axes. Preserve boundaries: 0.99999994 and 1.0 differ.
    import struct

    def f32(x):
        return struct.unpack("<f", struct.pack("<f", x))[0]

    previous = [-1] * 3
    consistent = [True] * 3
    for point in points:
        for axis, x in enumerate(point):
            value = math.floor(f32(f32(x) * f32(8)))
            initial = previous[axis] < 0
            consistent[axis] &= initial or previous[axis] == value
            if initial:
                previous[axis] = value
    return any(consistent)


def check_state(s):
    if not isinstance(s, dict) or s.get("schema") != 1:
        raise EvidenceError("invalid state schema")
    if not s.get("controller"):
        return None
    if type(s.get("size")) is not int or not 2 <= s["size"] <= 10:
        raise EvidenceError("invalid cube size")
    groups = s.get("groups")
    if not isinstance(groups, list) or len(groups) != 6:
        raise EvidenceError("six color groups required")
    solved = []
    for group in groups:
        points = group.get("points")
        if not isinstance(points, list) or len(points) != s["size"] ** 2:
            raise EvidenceError("missing color stickers")
        for p in points:
            if len(p) != 3 or not all(
                type(x) in [int, float] and math.isfinite(x) for x in p
            ):
                raise EvidenceError("invalid sticker coordinates")
        value = group_solved(points)
        solved.append(value)
        if type(group.get("native")) is not bool:
            raise EvidenceError("native group evidence missing")
        if not s.get("busy") and value != group["native"]:
            raise EvidenceError("native/group verifier disagreement")
    if type(s.get("native_solved")) is not bool:
        raise EvidenceError("native win evidence missing")
    if not s.get("busy") and all(solved) != s["native_solved"]:
        raise EvidenceError("native/verifier disagreement")
    return all(solved)


def grade(evidence, allow_oracle=False):
    if evidence.get("schema") != 1 or not evidence.get("trial_id"):
        raise EvidenceError("invalid trial envelope")
    if evidence.get("errors"):
        raise EvidenceError("runtime error: " + str(evidence["errors"]))
    if evidence.get("oracle_used") and not allow_oracle:
        raise EvidenceError("oracle evidence cannot be submitted as model gameplay")
    records = evidence.get("snapshots")
    if (
        not records
        or records[0].get("reason") != "initial"
        or records[-1].get("reason") != "final"
    ):
        raise EvidenceError("initial/final evidence missing")
    if evidence.get("ended_at", 0) < evidence.get("started_at", 0):
        raise EvidenceError("invalid timestamps")
    eligible = set()
    previous_time = 0
    for record in records:
        if record["time"] < previous_time:
            raise EvidenceError("out-of-order evidence")
        previous_time = record["time"]
        s = record["state"]
        solved = check_state(s)
        if (
            s.get("controller")
            and s.get("size") == 3
            and s.get("state") == 1
            and not s.get("busy")
            and solved is False
        ):
            eligible.add(s["epoch"])
    final = records[-1]["state"]
    solved = check_state(final)
    manual = [
        e
        for e in final.get("events", [])
        if e.get("kind") == "turn"
        and e.get("manual")
        and e.get("epoch") == final.get("epoch")
    ]
    valid = (
        final.get("epoch") in eligible
        and len(manual) > 0
        and final.get("size") == 3
        and final.get("state") in [1, 2]
        and not final.get("busy")
    )
    reward = 1.0 if valid and solved else 0.0
    return {
        "reward": reward,
        "reason": "solved after valid scramble"
        if reward
        else "no valid completed 3x3 solve",
        "manual_turns": len(manual),
        "eligible_epochs": sorted(eligible),
        "final_epoch": final.get("epoch"),
        "native_solved": final.get("native_solved"),
        "oracle_used": evidence.get("oracle_used", False),
    }
