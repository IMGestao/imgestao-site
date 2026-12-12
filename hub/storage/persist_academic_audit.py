"""Preflight and verified upload within the academic App Folder; never deletes legacy files."""
import hashlib
import json
import os
from pathlib import Path
import urllib.request as u
from urllib.parse import urlencode
from urllib.error import HTTPError
import zipfile

OLD="/IM Estratégia e Gestão/Dados/OpenAlex/2026-12-07/openalex-instituicoes-2026-12-07.zip"
DEST="/IM Estratégia e Gestão/Dados/Silver/Acadêmico/openalex-annual-calendar.zip"
SIZE=1995991256
OLD_SIZE=245693181
OLD_ID="id:4wI7-dmwu5IAAAAAAAAACQ"
ARTIFACT=16368198486
BLOCK=4*1024*1024
CHUNK=32*1024*1024

def request(url,data,headers,stage):
    try:
        return u.urlopen(u.Request(url,data=data,headers=headers),timeout=120)
    except HTTPError as exc:
        try:
            detail=json.loads(exc.read(65536))
            summary=detail.get("error_summary","").split("/")
            tags=[v for v in summary if v and v.replace("_","").isalnum() and len(v)<40][:3]
        except (ValueError,AttributeError):
            tags=[]
        raise RuntimeError(f"{stage}: HTTP {exc.code}; tags={tags}") from None

def main():
    secret={k:os.environ["DROPBOX_"+k] for k in ("APP_KEY","APP_SECRET","REFRESH_TOKEN")}
    with request("https://api.dropboxapi.com/oauth2/token",urlencode(dict(grant_type="refresh_token",refresh_token=secret["REFRESH_TOKEN"],client_id=secret["APP_KEY"],client_secret=secret["APP_SECRET"])).encode(),{"Content-Type":"application/x-www-form-urlencoded"},"OAuth") as res:
        token=json.load(res)["access_token"]
    print("::add-mask::"+token)
    auth={"Authorization":"Bearer "+token}
    def api(route,arg=None):
        headers=dict(auth,**{"Content-Type":"application/json"})
        if route.startswith("users/"):
            headers.pop("Dropbox-API-Path-Root",None)
        with request("https://api.dropboxapi.com/2/"+route,json.dumps(arg).encode(),headers,route) as res:
            return json.load(res)
    def content(route,arg,data):
        headers=dict(auth,**{"Content-Type":"application/octet-stream","Dropbox-API-Arg":json.dumps(arg,ensure_ascii=True)})
        with request("https://content.dropboxapi.com/2/"+route,data,headers,route) as res:
            raw=res.read()
            return json.loads(raw) if raw else None
    account=api("users/get_current_account")
    if account.get("root_info",{}).get("root_namespace_id")!="14238776305":
        raise RuntimeError("Unexpected Dropbox account")
    parent=api("files/get_metadata",{"path":DEST.rsplit("/",1)[0]})
    if parent.get(".tag")!="folder":
        raise RuntimeError("Destination parent not a folder")
    listing=api("files/list_folder",{"path":DEST.rsplit("/",1)[0],"limit":100})
    if listing.get("has_more") or any(e.get("name","").casefold()==DEST.rsplit("/",1)[1].casefold() for e in listing["entries"]):
        raise RuntimeError("Destination exists or listing incomplete")
    usage=api("users/get_space_usage")
    allocation=usage["allocation"]
    if allocation.get(".tag")!="individual":
        raise RuntimeError("Unexpected quota allocation")
    free=allocation["allocated"]-usage["used"]
    print(f"App-relative destination verified; free={free}; required={SIZE}; shortfall={max(0,SIZE-free)}",flush=True)
    if os.environ.get("TRANSFER_APPROVED")!="yes":
        print("PREFLIGHT_OK: awaiting confirmed private destination and available quota",flush=True)
        return
    if free<SIZE:
        raise RuntimeError("Insufficient quota; authorized legacy archive must be handled outside app sandbox")
    path=Path("academic-audit.zip")
    # GitHub API redirects to a signed download URL; do not forward credentials.
    class NoRedirect(u.HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs):
            return None
    opener=u.build_opener(NoRedirect())
    url=f"https://api.github.com/repos/IMGestao/imgestao-site/actions/artifacts/{ARTIFACT}/zip"
    try:
        response=opener.open(u.Request(url,headers={"Authorization":"Bearer "+os.environ["GH_TOKEN"],"Accept":"application/vnd.github+json"}),timeout=120)
    except HTTPError as exc:
        if exc.code not in (301,302,303,307,308):
            raise RuntimeError(f"GitHub artifact: HTTP {exc.code}") from None
        location=exc.headers["Location"]
        if not location.startswith("https://"):
            raise RuntimeError("Invalid artifact download redirect")
        response=u.urlopen(location,timeout=120)
    h=hashlib.sha256()
    with response, path.open("wb") as out:
        while block:=response.read(BLOCK):
            out.write(block)
        out.flush()
    if path.stat().st_size!=SIZE:
        raise RuntimeError(f"Artifact size mismatch: {path.stat().st_size}")
    with path.open("rb") as f:
        while block:=f.read(BLOCK):
            h.update(hashlib.sha256(block).digest())
    digest=h.hexdigest()
    with zipfile.ZipFile(path) as z:
        if not any(n.endswith("audit-report.json") for n in z.namelist()):
            raise RuntimeError("Audit report missing")
        audit=[n for n in z.namelist() if n.endswith("audit-report.json")]
        if len(audit)!=1:
            raise RuntimeError("Ambiguous audit report")
        report=json.loads(z.read(audit[0]))
        if (report.get("status"),report.get("uniqueWorks"),report.get("completeInstitutions"))!=("audited",592803,48):
            raise RuntimeError("Audit report mismatch")
    print(f"Source verified: {SIZE} bytes; Dropbox content hash {digest}",flush=True)
    usage=api("users/get_space_usage")
    if usage["allocation"]["allocated"]-usage["used"]<SIZE:
        raise RuntimeError("Insufficient quota after source verification")
    # Stage all data in an upload session, then commit without overwrite.
    with path.open("rb") as f:
        first=f.read(CHUNK)
        sid=content("files/upload_session/start",{"close":False},first)["session_id"]
        offset=len(first)
        while offset<SIZE:
            chunk=f.read(CHUNK)
            content("files/upload_session/append_v2",{"cursor":{"session_id":sid,"offset":offset},"close":False},chunk)
            offset+=len(chunk)
            print(f"Staged {offset}/{SIZE}",flush=True)
    result=content("files/upload_session/finish",{"cursor":{"session_id":sid,"offset":SIZE},"commit":{"path":DEST,"mode":"add","autorename":False,"mute":True}},b"")
    stored=api("files/get_metadata",{"path":DEST})
    if stored.get("size")!=SIZE or stored.get("content_hash")!=digest:
        raise RuntimeError("Destination integrity mismatch")
    print(f"VERIFIED_UPLOAD bytes={SIZE} content_hash={digest} id={stored.get('id')}",flush=True)

if __name__=="__main__":
    main()
