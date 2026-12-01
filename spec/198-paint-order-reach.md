Source: [issue 198](https://github.com/julian-perge/blender-addon-rs317-667mqo-makeup/issues/198) (the paint order takes a reach). Refs [issue 196](https://github.com/julian-perge/blender-addon-rs317-667mqo-makeup/issues/196) and [ADR 0039](../docs/adr/0039-a-scripted-player-paints-in-the-client-order-by-moving-each-face-along-its-view-ray.md).

# Spec: A reach for the paint order, V1

Status: approved

Commands, structure and code style are in [AGENTS.md](../AGENTS.md) and [CODING_STANDARDS.md](../CODING_STANDARDS.md). The issue is one task with acceptance criteria, so it went straight to Build.

## Objective

A player with the paint order does not cover scenery that stands in front of its far parts, and its close overlaps (the visor slits, the amulet) still paint in the client's order.

## Public seams

- `scripting.paint_in_client_order(player, *, attached=(), reach=None)`. `reach` is in world units. None keeps the behaviour of spec 196.

## Behaviour

1. A vertex of a face of paint level n moves to `min(d, max(t, d - reach (n + 1) / 18))`, where d is its true depth and t its depth with no reach.
2. Each call sets the reach of the player. The body, the other parts and the attached objects all use it. Two players keep their own reach.
3. A modifier of an earlier call gets the player's node groups, so it uses the reach too.

## Refusals

A reach that is not above 0, before any change.

## Tests

In `tests/blender/test_scripting.py`: every vertex of the body, the parts and an attached object at the depth of the formula, under a perspective and an orthographic camera; a reach of 1000 gives the result with no reach; the parts and the attached object share the reach and a later call sets it; two players keep their own reach; a reach of 0 is refused.
