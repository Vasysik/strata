"""Produce a local DEV C1-wire terrain carrier from actual A03 near cells.

The carrier has its own development source identity. It never uses the
released 004 WorldId, an unsigned arbitrary terrain substitute, or an
engineered overlay. A05/A07 scene admission is a separate step.
"""
import argparse
import base64
import hashlib
import io
import json
import struct
import zipfile
from pathlib import Path

from verify_seam_approaches import audit, require
from verify_seam_profile import Tile, WET_LIMIT

CHUNK_CM = 10000
STEP_CM = 1000
REGION_CM = 400000
FINAL_EPOCH = 6
SLOPE_LIMIT_PERMILLE = 250
SOURCE_SEED = bytes(range(32))
A03_REV = "abb22b4b014b0c7b4fa5cf1818a21738b3a61c8d"
FROZEN_WORLD = "347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b"


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def digest(domain,value):
    return dom(domain,canonical(value)).hex()


def dom(domain, payload):
    return hashlib.sha256(domain + b"\0" + payload).digest()


def encode64(raw):
    return base64.b64encode(raw).decode("ascii")


def tile_assumptions(receipt):
    return {
        "scope": "noncanonical development-only source carrier; never 004 or public world",
        "planning_context_id": receipt["planning_context"],
        "source_generator_revision": A03_REV,
        "sampling": "100m A03 aligned triangles subdivided to 10m steps; floor exact rational displacement to cm",
        "wetness": "reject entire window for wet/channel, unresolved basin, or flood flag >=800",
        "slope_limit_permille": SLOPE_LIMIT_PERMILLE,
        "surface_material_id": 1,
        "epoch": FINAL_EPOCH,
    }


def producer_hash(directory):
    material=b""
    for name in ("export_dev_terrain_c1.py","verify_seam_approaches.py","verify_seam_profile.py"):
        body=(directory/name).read_bytes()
        material += name.encode()+b"\x00"+len(body).to_bytes(8,"little")+body
    return dom(b"STRATA/a00-dev-carrier-code/v1",material)


def manifest(params, generator_code_sha):
    parameter_hash = hashlib.sha256(canonical(params)).digest()
    require(len(generator_code_sha)==32 and generator_code_sha!=bytes(32), "missing terrain carrier producer commitment")
    program_hash = dom(b"STRATA/a00-dev-carrier-generator/v1", bytes.fromhex(A03_REV)+generator_code_sha)
    data = (
        b"STRATAC1" + bytes([1,0,0,0,1,0,0,0]) + b"STRATA-A03-DEV01"
        + SOURCE_SEED + program_hash + parameter_hash
        + struct.pack("<qqIIII", 99000000, 1000000, REGION_CM, CHUNK_CM, FINAL_EPOCH, 1)
    )
    require(len(data)==160, "invalid C1 manifest size")
    world = dom(b"STRATA/world/C1", data)
    require(world.hex()!=FROZEN_WORLD,"candidate attempted to relabel 004")
    return data, world


def decode_chunks(raw, keys):
    wanted = {(cx//40,cz//40) for cx,cz in keys}
    loaded = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        for x,z in wanted:
            pref = f"{x}_{z}/"
            require(pref+"metro.tsv" in archive.namelist() and pref+"nature.bin" in archive.namelist(),
                    "absent requested source region")
            header = archive.read(pref+"metro.tsv").decode().splitlines()[0].split("\t")
            tile = Tile(archive.read(pref+"nature.bin"),header)
            require(tile.raw[8:40] == dom(b"STRATA/a03-nature-dev/v1",SOURCE_SEED),
                    "wrong original A03 nature algorithm/seed")
            loaded[(x,z)] = tile
    for (x,z), a in loaded.items():
        for dx,dz in ((1,0),(0,1)):
            b = loaded.get((x+dx,z+dz))
            if b is None:
                continue
            for i in range(41):
                ai = i*41+40 if dx else 40*41+i
                bi = i*41 if dx else i
                require(a.raw[68+ai*32:68+(ai+1)*32]==b.raw[68+bi*32:68+(bi+1)*32],
                        "split or incompatible A03 source edge")
    return loaded


def coarse_grid(tile, cx, cz):
    ix,iz = cx%40,cz%40
    a,b,c,d = [tile.cell(x,z) for x,z in ((ix,iz),(ix+1,iz),(ix,iz+1),(ix+1,iz+1))]
    require(all(kind==0 and flags&2==0 and flood<WET_LIMIT for _,_,flood,kind,flags in (a,b,c,d)),
            f"water or unresolved source cell at {(cx,cz)}")
    a,b,c,d = (p[0] for p in (a,b,c,d))
    gradients=((b-a,c-a),(d-c,d-b))
    require(all((dx*dx+dz*dz)*1000**2 <= (SLOPE_LIMIT_PERMILLE*CHUNK_CM)**2 for dx,dz in gradients),
            f"coarse slope exceeds explicit dry-pass limit at {(cx,cz)}")
    heights=[]
    rem_max=0
    for j in range(11):
        z=j*STEP_CM
        for i in range(11):
            x=i*STEP_CM
            if x+z<=CHUNK_CM:
                exact=a*(CHUNK_CM-x-z)+b*x+c*z
            else:
                exact=b*(CHUNK_CM-z)+c*(CHUNK_CM-x)+d*(x+z-CHUNK_CM)
            y,rem=divmod(exact,CHUNK_CM)
            heights.append(y)
            rem_max=max(rem_max,rem)
    for j in range(10):
        for i in range(10):
            k=j*11+i
            a,b,c,d=(heights[k+x] for x in (0,1,11,12))
            for dx,dz in ((b-a,c-a),(d-c,d-b)):
                require((dx*dx+dz*dz)*1000**2 <= (SLOPE_LIMIT_PERMILLE*STEP_CM)**2,
                        f"quantized fine triangle slope exceeds limit at {(cx,cz)}")
    return heights,rem_max


def encode_record(world, key, heights):
    cx,cz=key
    value=struct.pack("<qqIBqqqII", cx,cz,FINAL_EPOCH,0,cx*CHUNK_CM,0,cz*CHUNK_CM,STEP_CM,len(heights))
    value+=struct.pack("<121qH",*heights,1)
    raw=b"\x01\x00"+world+value
    require(len(raw)==1057,"wrong C1 terrain record length")
    return raw,dom(b"STRATA/record/C1", struct.pack("<H",10)+raw).hex()


def build(raw, rect, code_sha):
    a,b,c,d=rect
    require(a<=c and b<=d and (c-a+1)*(d-b+1)<=64 and all(abs(x)<9900 for x in rect),
            "coverage must be a complete bounded rectangle of <=64 chunks")
    keys = [(x,z) for x in range(a,c+1) for z in range(b,d+1)]
    receipt = audit(raw)
    # A03 samples exactly on a boundary using half-open ownership. Fetch
    # the extra exact source tile if a right/far edge crosses an A03 region.
    halo = {(cx+dx,cz+dz) for cx,cz in keys for dx,dz in ((0,0),(1,0),(0,1),(1,1))}
    loaded = decode_chunks(raw,halo)
    params = tile_assumptions(receipt)
    manifest_bytes, world=manifest(params,code_sha)
    samples={}
    coverage=[]
    qmax=0
    for key in keys:
        cx,cz=key
        tile=loaded[(cx//40,cz//40)]
        values,rem=coarse_grid(tile,cx,cz)
        for index,y in enumerate(values):
            x = cx*CHUNK_CM+(index%11)*STEP_CM
            z = cz*CHUNK_CM+(index//11)*STEP_CM
            exact,wet = loaded[(x//REGION_CM,z//REGION_CM)].ground(x,z)
            require(exact==y,"A03 half-open edge elevation disagrees")
            require(not wet,f"water or unresolved half-open source at {(x,z)}")
        for dx,dz in ((-1,0),(0,-1)):
            other=samples.get((cx+dx,cz+dz))
            if other is None:
                continue
            left=values[::11] if dx else values[:11]
            right=other[10::11] if dx else other[-11:]
            require(left==right,"split or incompatible C1 subdivision edge")
        samples[key]=values
        blob,h=encode_record(world,key,values)
        coverage.append({"chunk":key,"source_A03_tile_sha256":tile.sha,"c1_record_hash":h,
                         "raw_sha256":hashlib.sha256(blob).hexdigest(),"record_b64":encode64(blob)})
        qmax=max(qmax,rem)
    out={"schema":"STRATA_A00_DEV_TERRAIN_C1_CARRIER_V1","official_world":False,
         "full_A07_scene_accepted":False,"engineered_surfaces_present":False,
         "source_ZIP_sha256":receipt["archive_sha256"],"experimental_source_world_id":world.hex(),
         "manifest_b64":encode64(manifest_bytes),"committed_parameters":params,
         "producer_code_sha256":code_sha.hex(),
         "coordinate_order":"x,y,z; signed integer centimeters",
         "latest_static_epoch":FINAL_EPOCH,"rect_chunk":rect,
         "max_quantization_cm":{"numerator":qmax,"denominator":CHUNK_CM},
         "chunks":coverage}
    out["content_sha256"]=digest(b"STRATA/a00-dev-terrain-c1-carrier/v1",out)
    return out


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    p.add_argument("rectangle",nargs=4,type=int,metavar=("MIN_CX","MIN_CZ","MAX_CX","MAX_CZ"))
    args=p.parse_args()
    code_sha=producer_hash(Path(__file__).parent)
    print(canonical(build(args.archive.read_bytes(),args.rectangle,code_sha)).decode())
