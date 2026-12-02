"""Apply literal diagnostics to the exact served runtime, only in Playwright."""
import hashlib

RUNTIME_SHA = "b1a6ac7eb2a33546d10671445cea2025215ef790a86af25338fc4427b95ed839"


def instrument(raw):
    if hashlib.sha256(raw).hexdigest() != RUNTIME_SHA:
        raise AssertionError("exact client runtime hash differs; refuse profiling substitutions")
    s=raw.decode("utf-8")

    def replace(before,after):
        nonlocal s
        if s.count(before)!=1:
            raise AssertionError(f"diagnostic marker missing or not unique: {before!r}")
        s=s.replace(before,after)

    replace("export async function openAgc2City({canvas,source,physics,engine,profile=null}){",
            "export async function openAgc2City({canvas,source,physics,engine,profile=null}){\n"
            " const perf=globalThis.__AGC3_PERF_PROBE;\n if(!perf)throw Error('diagnostic observer missing');")
    replace("const s=fn[n](...a);", "const s=perf.time('a07.'+n,()=>fn[n](...a));")
    replace("const packet=packetFor(window.body,window.revision);",
            "const packet=perf.time('physics.jsPacketEncoding',()=>packetFor(window.body,window.revision),{west:window.west});")
    replace("const ptr=fn.reserve(packet.length);",
            "const ptr=perf.time('physics.wasmReserve',()=>fn.reserve(packet.length),{bytes:packet.length});")
    replace("new Uint8Array(w.memory.buffer,ptr,packet.length).set(packet);",
            "perf.time('physics.copyIntoWasm',()=>new Uint8Array(w.memory.buffer,ptr,packet.length).set(packet),{bytes:packet.length});")
    replace("const input=await source.window(west,{signal:lifetime.signal});",
            "const input=await perf.wait('window.sourceCacheAndFetch',()=>source.window(west,{signal:lifetime.signal}),{west});")
    replace("const {body,catalog,spec}=await buildInput(input),revision=++lastRevision;",
            "const {body,catalog,spec}=await perf.wait('window.jsDecodeHashAndCatalog',()=>buildInput(input),{west}),revision=++lastRevision;")
    replace("const expected=await expectGpu(await projectScene(a02,spec));",
            "const projection=await perf.wait('window.a02ProjectScene',()=>projectScene(a02,spec),{west});\n"
            "   const expected=await perf.wait('window.jsExpectedGpuCatalog',()=>expectGpu(projection),{west});")
    replace("const prep=await renderer.prepareScene(next.spec,{generation:next.revision,expectedCatalog:next.catalog,\n"
            "    expectedNearCatalog:next.catalog,signal:lifetime.signal});",
            "const prep=await perf.wait('window.rendererPrepareAndReadback',()=>renderer.prepareScene(next.spec,{generation:next.revision,expectedCatalog:next.catalog,\n"
            "    expectedNearCatalog:next.catalog,signal:lifetime.signal}),{west});")
    replace("verifyGpu(prep.audit,next.expected,next.catalog);",
            "perf.time('window.jsVerifyActualGpu',()=>verifyGpu(prep.audit,next.expected,next.catalog),{west});")
    replace("let physicsPrepared=false,physicsUnsealed=false,gpuUnsealed=false,physicsSealed=false;\n   renderer.pause(true);",
            "let physicsPrepared=false,physicsUnsealed=false,gpuUnsealed=false,physicsSealed=false;\n"
            "   const transferPerf=perf.begin('window.atomicPublication',{source:prior.west,target:next.west,revision:next.revision});\n"
            "   perf.time('renderer.pauseForSeal',()=>renderer.pause(true));")
    replace("preparePhysics(next);physicsPrepared=true;",
            "perf.time('physics.prepareTotal',()=>preparePhysics(next),{west:next.west});physicsPrepared=true;")
    replace("renderer.commitSceneRetainingPrevious(next.revision);gpuUnsealed=true;",
            "perf.time('renderer.commitRetainingPrevious',()=>renderer.commitSceneRetainingPrevious(next.revision));gpuUnsealed=true;")
    replace("renderer.sealRetainedScene(next.revision);gpuUnsealed=false;",
            "perf.time('renderer.discardOldAfterSeal',()=>renderer.sealRetainedScene(next.revision));gpuUnsealed=false;")
    replace("if(!paused)renderer.pause(false);","if(!paused)perf.time('renderer.resumeAfterSeal',()=>renderer.pause(false));")
    replace("latest=null;fatal=e; // Never resume an unproved pairing after an error.\n    throw e;\n   }",
            "latest=null;fatal=e; // Never resume an unproved pairing after an error.\n"
            "    throw e;\n   }finally{perf.end(transferPerf);}")
    replace("preparePhysics(initial);pending=true;call('validate',initial.revision);",
            "perf.time('physics.prepareTotal',()=>preparePhysics(initial),{west:initialWest,cold:true});pending=true;call('validate',initial.revision);")
    return s


def route_profile(page, record):
    """Only the exact runtime request is modified in this diagnostic tab."""
    def handler(route):
        response=route.fetch()
        if not response.ok:
            raise AssertionError(f"exact runtime HTTP {response.status}")
        body=response.body()
        exact=instrument(body)
        record.update({"originalSha256":hashlib.sha256(body).hexdigest(),
                       "diagnosticResponseSha256":hashlib.sha256(exact.encode()).hexdigest(),
                       "url":response.url})
        headers={k:v for k,v in response.headers.items() if k.lower() not in ("content-length","content-encoding")}
        route.fulfill(status=response.status,headers=headers,body=exact)
    page.route("**/successor-agc2-runtime.mjs",handler)
