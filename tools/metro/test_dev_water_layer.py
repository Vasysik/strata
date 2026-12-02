"""Run against the original #47 Actions archive (artifact 15641783493)."""
from fractions import Fraction as F
import random
from pathlib import Path
import sys
from export_dev_water_layer import CHUNK_CM, WaterWorld, area2, region_water

def boundary(value, axis, line):
    points=[(F(int(x),d),F(int(z),d),y)
            for x,z,d,y in value["standing_water_vertices_rational_cm"]]
    result={}
    for i,j,k,kind in value["standing_water_triangles"]:
        tri=[points[t] for t in (i,j,k)]
        on=sorted(set(p[1-axis] for p in tri if p[axis]==line))
        if len(on)==2:
            result.setdefault((tri[0][2],kind),[]).append(on)
    merged={}
    for key, spans in result.items():
        out=[]
        for a,b in sorted(spans):
            if out and a<=out[-1][1]:
                out[-1][1]=max(out[-1][1],b)
            else:
                out.append([a,b])
        merged[key]=out
    return merged

def main(raw):
    world=WaterWorld(raw)
    known=[(-1,0),(0,0),(1,0),(15,-1)]
    active={}
    for rx,rz in known:
        src,centers,_=region_water(raw,rx,rz)
        tiles,channel_tiles,_=world.region(rx,rz)
        coords=sorted(set(tiles)|set(channel_tiles))
        objects={p:world.chunk(*p) for p in coords}
        source=sum(abs(area2(t))/2 for t,*_ in src)
        assert sum(F(x["standing_water_area_cm2"]) for x in objects.values())==source
        assert sum(len(x["owned_channel_centerlines_xzy_width_flow_kind_flags"])
                   for x in objects.values())==len(centers)
        assert all(not x["collision_admitted"] and not x["channel_surface_generated"] for x in objects.values())
        for (x,z),out in objects.items():
            vertices=[(F(int(a),d),F(int(b),d)) for a,b,d,_ in out["standing_water_vertices_rational_cm"]]
            assert all(x*CHUNK_CM<=a<=(x+1)*CHUNK_CM and z*CHUNK_CM<=b<=(z+1)*CHUNK_CM for a,b in vertices)
            assert all(area2([vertices[i] for i in tri[:3]])<0 for tri in out["standing_water_triangles"])
        active.update(objects)
    cross_region=0
    wet_seams=0
    for (x,z),obj in active.items():
        for axis,neighbor in enumerate(((x+1,z),(x,z+1))):
            rx,rz=neighbor[0]//40,neighbor[1]//40
            if (rx,rz) not in known:
                continue
            line=((x,z)[axis]+1)*CHUNK_CM
            face=boundary(obj,axis,line)
            assert face==boundary(active.get(neighbor) or world.chunk(*neighbor),axis,line), (x,z,axis)
            if face:
                wet_seams+=1
                cross_region+=obj["region_xz"]!=[rx,rz]
    keys=list(active)
    random.Random(141).shuffle(keys)
    cold=WaterWorld(raw)
    assert all(cold.chunk(*k)==active[k] for k in keys)
    assert active[8,3]["content_sha256"]=="c5e97db405741749149050e0563e674dc09d8bb332abdfc94ac5f4f735900717"
    assert world.chunk(8,4)["standing_water_triangles"]==[]
    for reject in (lambda: WaterWorld(raw[:-1]+bytes([raw[-1]^1])), lambda: world.chunk(4000,4000)):
        try:
            reject()
        except ValueError:
            pass
        else:
            raise AssertionError("fail-closed negative unexpectedly passed")
    print("PASS",len(active),"nonempty source water/channel chunks;",wet_seams,
          "wet seams,",cross_region,"cross-region wet seams; exact area, channel ownership and order")

if __name__=="__main__":
    main(Path(sys.argv[1]).read_bytes())
