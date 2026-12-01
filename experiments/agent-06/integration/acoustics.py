"""Render/audio-only A06 metadata from verified A05 plan; not an acoustic simulation."""
import struct

from c1_gallery import id_text

# Provisional absorption coefficients (permille) at low/mid/high bands,
# and synthesis hints. Artistic tuning, not measured building materials.
MATERIALS = [
    dict(id=1, name="concrete", absorption=[20, 35, 55], step_hz=350, step_decay_ms=130),
    dict(id=2, name="panel_joint", absorption=[30, 55, 75], step_hz=400, step_decay_ms=120),
    dict(id=3, name="asphalt", absorption=[35, 65, 110], step_hz=500, step_decay_ms=100),
    dict(id=4, name="steel", absorption=[10, 20, 30], step_hz=1800, step_decay_ms=220),
    dict(id=5, name="glass", absorption=[80, 35, 20], step_hz=2200, step_decay_ms=100),
    dict(id=6, name="paint", absorption=[20, 40, 65], step_hz=380, step_decay_ms=110),
]


def room_metadata(record, component_count):
    # A05's sorted room record prefix: id + local AABB (6 i64 cm).
    # Audit only; A01/A05 own the actual shared codec and validation.
    pos = 210 + component_count * 84
    if len(record) < pos + 4:
        raise ValueError("missing A05 room list")
    count, = struct.unpack_from("<I", record, pos)
    pos += 4
    if not 1 <= count <= 4096 or len(record) < pos + count * 80 + 4:
        raise ValueError("invalid A05 room count")
    result, last = [], ""
    for i in range(count):
        raw_id, *box = struct.unpack_from("<32s6q", record, pos + i * 80)
        room = id_text(raw_id.hex())
        if room <= last:
            raise ValueError("unsorted room ID")
        last = room
        dimensions = [(box[j+3] - box[j])/100 for j in range(3)]
        if any(not 0 < x <= 1000 for x in dimensions):
            raise ValueError("invalid room dimensions")
        x, y, z = dimensions
        volume = x*y*z
        area = 2*(x*y + x*z + y*z)
        # Empty hard-surface approximation, clamped for game audio.
        # Openings/occupancy are NOT acoustically measured; A10 owns
        # portal-based attenuation, actual mixer and transitions.
        rt60 = min(3.0, max(0.15, .161*volume/(area*.035)))
        result.append(dict(id=room, bounds_cm=box, volume_m3=round(volume, 3),
                           surface_m2=round(area, 3),
                           rt60_hint_ms=round(rt60*1000), profile="empty_hard_surface"))
    return result
