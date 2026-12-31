"""Real local HTTP smoke, actual Signal Bars and Centric, no browser automation."""
import base64,hashlib,http.client,json,threading
def check(server):
    t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
    def req(path,body=None,code=200):
        c=http.client.HTTPConnection("127.0.0.1",server.server_port,timeout=220)
        try:
            headers={"Host":server.host,"Origin":server.origin,"X-DiGEST-Token":server.token,"Content-Type":"application/json"}
            c.request("GET" if body is None else "POST",path,body=None if body is None else json.dumps(body),headers=headers)
            r=c.getresponse();raw=r.read();assert r.status==code,(path,r.status,raw[:500])
            return json.loads(raw) if r.getheader("Content-Type").startswith("application/json") else raw
        finally:c.close()
    try:
        assert b"CENTRIC LAB" in req("/") and b"PLAYGROUND" in req("/legacy")
        assert b"evPage" in req("/evolution.js")
        d=req("/api/demo/signal-bars");pair={k:d[k] for k in ("dataset","preset")}
        assert req("/api/preview",pair)["preview"]["bytes"]>0
        w=req("/api/library/create",{"name":"evolution-smoke",**pair})
        def args(w):return {"handle":w["handle"],**{k:w["status"][k] for k in ("live_revision","draft_revision")}}
        for value in (12,18):
            pair["dataset"]["metrics"][0]["value"]=value
            r=req("/api/library/preview",{**args(w),**pair,"interpret_correction":False})
            w["status"]=r["status"];w=req("/api/library/confirm",{**args(w),**{k:r["preview"][k] for k in ("preview_id","receipt_sha256")}})
        cp=req("/api/evolution/checkpoint",args(w))
        raw=base64.b64decode(cp["archive"]);assert hashlib.sha256(raw).hexdigest()==cp["receipt"]["archive_sha256"]
        assert cp["previous"]["revision"]==1 and cp["current"]["revision"]==2
        ref=req("/api/evolution/reference",{})
        ref["projects"]=ref["projects"][:2];ref["metrics"]["PROJECTS"]["value"]=2
        r=req("/api/evolution/render",{"input":ref,"mode":"B","correction":False,"verified_removals":[]})
        assert r["status"]=="READY" and hashlib.sha256(base64.b64decode(r["svg"])).hexdigest()==r["svg_sha256"]
        req("/api/evolution/confirm",{"preview_id":"wrong","svg_sha256":r["svg_sha256"]},400)
        assert req("/api/evolution/confirm",{k:r[k] for k in ("preview_id","svg_sha256")})["revision"]==1
        assert req("/api/evolution/render",{"input":ref,"mode":"B","correction":False,"verified_removals":[]})["status"]=="NOOP"
        print("EVOLUTION_HTTP_PASS: actual Signal Bars preview, two DurableWork confirmations, exact checkpoint/current/previous, real Centric B preview, stale reject, confirm and NOOP")
    finally:server.shutdown();server.server_close();t.join()
