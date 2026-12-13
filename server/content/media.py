"""Media upload and validation — T023 [US1]."""
from __future__ import annotations
import hashlib,json,os,uuid,time
from datetime import datetime,timezone
from io import BytesIO
from pathlib import Path
from typing import Any,Dict,Optional
from urllib.parse import urlparse
from PIL import Image,UnidentifiedImageError

MAX_UPLOAD_BYTES=20*1024*1024; MAX_WIDTH=16384; MAX_HEIGHT=16384; MAX_PIXELS=64_000_000
ALLOWED_FORMATS={"JPEG","PNG","GIF","WebP"}
_MIME={"JPEG":"image/jpeg","PNG":"image/png","GIF":"image/gif","WebP":"image/webp"}
# Stable public CDN base; publishing only accepts URLs below this host.
# Env-driven so the dedicated blog bucket (separate from FFXIV asset buckets)
# can be pointed at via local .env.local without code changes.
PUBLIC_BASE_URL=(os.environ.get("CONTENT_MEDIA_PUBLIC_BASE_URL") or "https://img.nightingalesilence.com/content/").strip()
if not PUBLIC_BASE_URL.endswith("/"): PUBLIC_BASE_URL+="/"
# COS object key prefix derived from the public base URL path
# (dedicated bucket → empty prefix; legacy shared bucket → "content/").
_KEY_PREFIX=urlparse(PUBLIC_BASE_URL).path.strip("/")
_R=Path(__file__).resolve().parent.parent.parent
_S=Path(os.environ.get("CONTENT_STUDIO_STAGING_DIR") or _R/".content-studio"/"staging").resolve()
_I=_S/"_media.json"
_L=_S/".index.lock"

def _ens(): _S.mkdir(parents=True,exist_ok=True)
def _load(): _ens(); return json.loads(_I.read_text("utf-8")) if _I.is_file() else {}

def _atomic_update(updater):
    _ens()
    fd=None
    for _ in range(20):
        try: fd=os.open(str(_L),os.O_CREAT|os.O_EXCL|os.O_RDWR); break
        except FileExistsError: time.sleep(0.05)
    if not fd: raise RuntimeError("lock")
    try:
        d=json.loads(_I.read_text("utf-8")) if _I.is_file() else {}
        updater(d)
        t=_I.with_suffix(".tmp"); t.write_text(json.dumps(d,ensure_ascii=False,indent=2),"utf-8")
        # Bounded backoff retry: Windows file locks (AV scan / leaked handles)
        # are transient; matches storage._save behaviour.
        last=None
        for i in range(5):
            try:
                t.replace(_I); break
            except OSError as e:
                last=e; time.sleep(0.05*(i+1))
        else:
            raise last
    finally:
        # Never leave a half-written temp index behind, on any path.
        try:
            _I.with_suffix(".tmp").unlink(missing_ok=True)
        except OSError:
            pass
        os.close(fd); _L.unlink(missing_ok=True)

class MediaValidationError(Exception):
    def __init__(s,c,m): s.code=c; s.message=m; super().__init__(m)

def validate_and_store(data,original_filename=""):
    if len(data)>MAX_UPLOAD_BYTES: raise MediaValidationError("BYTES_EXCEEDED","File too large")
    try: img=Image.open(BytesIO(data)); img.verify()
    except UnidentifiedImageError: raise MediaValidationError("NOT_IMAGE","Not a valid image")
    except Exception: raise MediaValidationError("CORRUPT","Image corrupt")
    fmt=img.format
    if fmt not in ALLOWED_FORMATS: raise MediaValidationError("BAD_FORMAT",f"Format {fmt} not allowed")
    img=Image.open(BytesIO(data)); w,h=img.size
    if w>MAX_WIDTH or h>MAX_HEIGHT: raise MediaValidationError("DIMENSIONS_EXCEEDED","Dimensions too large")
    if w*h>MAX_PIXELS: raise MediaValidationError("PIXELS_EXCEEDED","Pixel count too large")
    mid=str(uuid.uuid4()); ext=fmt.lower()
    if ext=="jpeg": ext="jpg"
    fn=f"{mid}.{ext}"
    fp=_S/fn; fp.parent.mkdir(parents=True,exist_ok=True); fp.write_bytes(data)
    ts=datetime.now(timezone.utc).isoformat()
    obj={"id":mid,"mediaType":_MIME[fmt],"byteSize":len(data),
         "width":w,"height":h,"status":"STAGED","publicObjectKey":fn,"createdAt":ts}
    _atomic_update(lambda d: d.update({mid:obj}))
    return obj

def get_media(mid): return _load().get(mid)

def check_cdn_accessibility(mid):
    obj=get_media(mid)
    if not obj: raise FileNotFoundError(f"Media {mid} not found")
    import urllib.request,urllib.error
    url=PUBLIC_BASE_URL+obj['publicObjectKey']
    result={"ok":False,"statusCode":0,"contentType":"","publiclyReadable":False,"stableUrl":True}
    try:
        req=urllib.request.Request(url,method="HEAD"); req.add_header("User-Agent","ContentStudio/1.0")
        resp=urllib.request.urlopen(req,timeout=10)
        ct=resp.headers.get("Content-Type","")
        result["statusCode"]=resp.status; result["contentType"]=ct
        result["ok"]=resp.status==200 and ct.startswith("image/")
        result["publiclyReadable"]=result["ok"]
    except urllib.error.HTTPError as e: result["statusCode"]=e.code
    except Exception: pass
    ts=datetime.now(timezone.utc).isoformat()
    _atomic_update(lambda d: _apply_check(d,mid,url,result,ts))
    return {"media":get_media(mid),"result":result}

def _apply_check(d,mid,url,result,ts):
    o=d.get(mid)
    if not o: return
    o["status"]="REMOTE_VERIFIED" if result["ok"] else "STAGED"
    o["publicUrl"]=url if result["ok"] else o.get("publicUrl")
    if result["ok"]: o["remoteCheckedAt"]=ts
    o["publiclyReadable"]=result["publiclyReadable"]
    o["stableUrl"]=result["stableUrl"]


class MediaUploadError(Exception):
    def __init__(s,c,m): s.code=c; s.message=m; super().__init__(m)

def _cos_client():
    from qcloud_cos import CosConfig as QcloudCosConfig, CosS3Client
    from . import config
    cfg=config.get_cos_config()
    client=CosS3Client(QcloudCosConfig(Region=cfg["region"],SecretId=cfg["secretId"],SecretKey=cfg["secretKey"]))
    return client,cfg

def _object_key(obj): return (_KEY_PREFIX+"/" if _KEY_PREFIX else "")+obj["publicObjectKey"]

def upload_to_cdn(mid):
    """Upload one staged media file to the configured COS bucket, then run the
    public CDN HEAD check so the media becomes REMOTE_VERIFIED (publish gate).
    Never raises for CDN-check failures — those surface via media status."""
    obj=get_media(mid)
    if not obj: raise FileNotFoundError(f"Media {mid} not found")
    if obj.get("status")=="REMOTE_VERIFIED" and str(obj.get("publicUrl","")).startswith(PUBLIC_BASE_URL):
        return {"media":obj,"uploaded":False,"result":{"ok":True,"skipReason":"already-verified"}}
    fp=_S/obj["publicObjectKey"]
    if not fp.is_file(): raise MediaUploadError("FILE_MISSING","Staged media file is missing")
    try:
        client,cfg=_cos_client()
    except RuntimeError as e:
        raise MediaUploadError("COS_NOT_CONFIGURED",str(e))
    except ImportError:
        raise MediaUploadError("COS_NOT_CONFIGURED","cos-python-sdk-v5 is not installed (pip install -r server/content/requirements.txt)")
    try:
        with fp.open("rb") as body:
            client.put_object(Bucket=cfg["bucket"],Key=_object_key(obj),Body=body,
                              ContentType=str(obj.get("mediaType") or "application/octet-stream"),
                              CacheControl="public, max-age=31536000, immutable")
    except MediaUploadError: raise
    except Exception as e:
        raise MediaUploadError("UPLOAD_FAILED",f"COS upload failed: {type(e).__name__}")
    checked=check_cdn_accessibility(mid)
    return {"media":checked["media"],"uploaded":True,"result":checked["result"]}

def upload_pending():
    """One-click sync: upload every staged media that is not yet served from the
    configured public base, then CDN-check each. Per-item failures are reported,
    never raised, so the caller always gets a full result list."""
    pending=[o for o in _load().values()
             if o.get("status")!="REMOTE_VERIFIED" or not str(o.get("publicUrl","")).startswith(PUBLIC_BASE_URL)]
    results=[]
    for o in pending:
        r={"id":o["id"],"publicObjectKey":o.get("publicObjectKey"),"ok":False}
        try:
            out=upload_to_cdn(o["id"])
            m=out["media"]
            r["ok"]=m.get("status")=="REMOTE_VERIFIED"
            r["status"]=m.get("status")
            if out.get("uploaded") is False:
                r["detail"]="already-verified"
            else:
                res=out.get("result") or {}
                r["detail"]="cdn check ok" if r["ok"] else f"cdn check failed (HTTP {res.get('statusCode',0) or 'unreachable'})"
        except MediaUploadError as e:
            r["status"]=e.code; r["detail"]=e.message
        except FileNotFoundError:
            r["status"]="NOT_FOUND"; r["detail"]="media record missing"
        results.append(r)
    return {"count":len(results),"uploaded":sum(1 for r in results if r["ok"]),"results":results}
