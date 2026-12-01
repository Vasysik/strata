"""Strict presentation-side comparison of actual producer TerrainTile DTOs.
No source hash computation or terrain generation: A01 owns the canonical decoder."""
import re

def tile_catalog(tiles):
    if not isinstance(tiles,list) or not 1<=len(tiles)<=64:
        raise ValueError("invalid TerrainTile catalog size")
    result={}
    hashes=set()
    for t in tiles:
        chunk=t["chunk"]
        h=t["sourceHash"]
        if (not isinstance(chunk,list) or len(chunk)!=2 or
            any(type(v) is not int for v in chunk) or
            not isinstance(h,str) or not re.fullmatch("[0-9a-f]{64}",h) or
            h=="0"*64 or tuple(chunk) in result or h in hashes):
            raise ValueError("invalid/duplicate TerrainTile source")
        result[tuple(chunk)]=t
        hashes.add(h)
    return result

def require_exact_terrain(projection,native,source_catalog,handoff):
    actual=tile_catalog(projection["tiles"])
    expected=tile_catalog(native["tiles"])
    if actual!=expected:
        raise ValueError("A02/A05/A07 exact TerrainTile records differ")
    catalog={",".join(map(str,k)):t["sourceHash"] for k,t in actual.items()}
    if source_catalog!={"worldId":projection["worldId"],
                        "planHash":projection["plan"]["sourceHash"],
                        "tileHashes":catalog}:
        raise ValueError("A05 native renderer source catalog differs")
    required=set()
    for tile in handoff["engineered_tiles"]:
        key=tuple(tile["chunk"])
        t=actual.get(key)
        if key in required or t is None or t["heights"]!=tile["surface"] or t["stepCm"]!=tile["step_cm"]:
            raise ValueError("A03/A04 engineered tile handoff mismatch")
        required.add(key)
    if not required:
        raise ValueError("empty A04 engineered tile handoff")
    return catalog
