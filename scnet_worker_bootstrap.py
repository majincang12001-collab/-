#!/usr/bin/env python3
"""SCNet BW worker: secure enrollment, heartbeat, smoke-test generation and result upload."""
import os, sys, json, time, pathlib, urllib.request, urllib.error, socket, platform, threading, io, zipfile, hashlib

BASE = "https://1.15.66.163"
NODE_ID = os.environ.get("SCNET_NODE_ID", "scnet-bw-worker")
CFG = pathlib.Path.home()/".config"/"manga-console"
KEY_FILE = CFG/"scnet-bw-worker.key"

def request(path, method="GET", key=None, token=None, payload=None, timeout=20, raw=None, content_type="application/json"):
    data = raw if raw is not None else (None if payload is None else json.dumps(payload).encode())
    headers={}
    if data is not None: headers["Content-Type"]=content_type
    if key: headers["X-Worker-Key"]=key
    if token: headers["X-Setup-Token"]=token
    req=urllib.request.Request(BASE+path,data=data,headers=headers,method=method)
    with urllib.request.urlopen(req,timeout=timeout) as r:
        body=r.read()
        return json.loads(body) if body else {}

def get_hardware():
    info={"node_id":NODE_ID,"hostname":socket.gethostname(),"partition":"华中一区A区",
          "job_id":os.environ.get("SCNET_JOB_ID",""),
          "gpu_summary":"BW GPU / HIP runtime","python":platform.python_version(),
          "torch":"unknown","dtk_detected":False}
    try:
        import torch
        info["torch"]=torch.__version__
        info["dtk_detected"]=bool(torch.cuda.is_available())
        if torch.cuda.is_available():
            p=torch.cuda.get_device_properties(0)
            info["gpu_summary"]=f"{p.name} / {int(p.total_memory/1024/1024)} MiB / {getattr(p,'gcnArchName','BW')}"
    except Exception as e:
        info["torch_error"]=type(e).__name__
    return info

def enroll():
    token=os.environ.get("SCNET_ENROLL_TOKEN","").strip()
    if not token:
        print("SCNET_ENROLL_TOKEN is missing; refusing to start.",flush=True); sys.exit(2)
    result=request("/api/worker/scnet/enroll","POST",token=token,payload={})
    key=result.get("worker_key")
    if not key: raise RuntimeError("enrollment did not return a worker credential")
    CFG.mkdir(parents=True,exist_ok=True)
    fd=os.open(str(KEY_FILE),os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
    with os.fdopen(fd,"w") as f: f.write(key)
    os.chmod(KEY_FILE,0o600)
    os.environ.pop("SCNET_ENROLL_TOKEN",None)
    print("SCNet worker enrollment completed; credential stored locally.",flush=True)
    return key

def heartbeat_forever(key,hw):
    while True:
        try: request("/api/worker/scnet/heartbeat","POST",key=key,payload=hw,timeout=15)
        except Exception as e: print("Heartbeat warning:",type(e).__name__,str(e)[:180],flush=True)
        time.sleep(30)

def run_smoke_job(job,key):
    import torch
    from diffusers import StableDiffusionPipeline
    torch.backends.cuda.enable_flash_sdp(False)
    torch.backends.cuda.enable_mem_efficient_sdp(False)
    torch.backends.cuda.enable_math_sdp(True)
    model="segmind/tiny-sd"
    print("Loading smoke-test model",model,flush=True)
    pipe=StableDiffusionPipeline.from_pretrained(model,torch_dtype=torch.float16,safety_checker=None)
    pipe.to("cuda")
    with torch.inference_mode():
        image=pipe(job.get("prompt") or "A cinematic night scene under a dark cloudy sky, detailed Chinese donghua illustration.",
                   num_inference_steps=10,height=512,width=512).images[0]
    image_buffer=io.BytesIO()
    image.save(image_buffer,format="PNG")
    image_bytes=image_buffer.getvalue()
    digest=hashlib.sha256(image_bytes).hexdigest()
    manifest={"job_id":job["job_id"],"node_id":NODE_ID,"model":model,"width":512,"height":512,
              "steps":10,"sha256":digest,"bytes":len(image_bytes),"created_at":time.time()}
    archive=io.BytesIO()
    with zipfile.ZipFile(archive,"w",zipfile.ZIP_DEFLATED) as z:
        z.writestr("result.png",image_bytes)
        z.writestr("manifest.json",json.dumps(manifest,ensure_ascii=False).encode())
    print("Uploading verified smoke-test image",flush=True)
    result=request("/api/worker/scnet/result?job_id="+job["job_id"],"POST",key=key,
                   raw=archive.getvalue(),content_type="application/zip",timeout=120)
    print("ROUNDTRIP_RESULT",json.dumps(result,ensure_ascii=False),flush=True)

def main():
    CFG.mkdir(parents=True,exist_ok=True)
    key=KEY_FILE.read_text().strip() if KEY_FILE.exists() else ""
    if os.environ.get("SCNET_ENROLL_TOKEN") or not key: key=enroll()
    hw=get_hardware()
    threading.Thread(target=heartbeat_forever,args=(key,hw),daemon=True).start()
    print("SCNet BW worker started; heartbeat thread active; task poll every 10s.",flush=True)
    while True:
        try:
            result=request("/api/worker/scnet/next","GET",key=key,timeout=15)
            job=result.get("job")
            if job:
                try:
                    if job.get("task_type")!="scnet_roundtrip_test":
                        raise RuntimeError("Unsupported SCNet task type: "+str(job.get("task_type")))
                    print("ROUNDTRIP_TASK_STARTED",job.get("job_id"),flush=True)
                    run_smoke_job(job,key)
                except Exception as e:
                    msg=(type(e).__name__+": "+str(e))[:1800]
                    req=urllib.request.Request(BASE+"/api/worker/scnet/fail?job_id="+job["job_id"],
                        data=msg.encode(),headers={"X-Worker-Key":key,"Content-Type":"text/plain"},method="POST")
                    try:
                        with urllib.request.urlopen(req,timeout=20) as response: response.read()
                    except Exception: pass
                    print("TASK_FAILED",msg,flush=True)
            time.sleep(10)
        except urllib.error.HTTPError as e:
            print("HTTP",e.code,"from platform; will retry.",flush=True); time.sleep(15)
        except Exception as e:
            print("Worker loop warning:",type(e).__name__,str(e)[:240],flush=True); time.sleep(15)

if __name__=="__main__": main()