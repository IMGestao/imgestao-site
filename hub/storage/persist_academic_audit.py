"""Prepare and verify the academic App Folder layout; no file deletion or upload."""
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
    # App Folder paths are relative to the app root; no Path-Root header.
    account=api("users/get_current_account")
    if account.get("root_info",{}).get("root_namespace_id")!="14238776305":
        raise RuntimeError("Unexpected Dropbox account")
    listing=api("files/list_folder",{"path":"","limit":100})
    print("App root accessible",flush=True)
    # Create the approved parallel structure without moving existing folders.
    folders=["/IM Estratégia e Gestão","/IM Estratégia e Gestão/Dados"]
    base=folders[-1]
    for layer,children in {"Bronze":["OpenAlex","Crossref","Outras Fontes"],"Silver":["Acadêmico"],"Gold":["Indicadores","Séries Históricas","Cobertura"],"Controle":["Catálogos","Checkpoints","Manifestos","Auditorias","Logs"]}.items():
        folders.append(base+"/"+layer)
        folders.extend(base+"/"+layer+"/"+child for child in children)
    for folder in folders:
        parent,name=folder.rsplit("/",1)
        page=api("files/list_folder",{"path":parent,"limit":100})
        if page.get("has_more"):
            raise RuntimeError("Folder listing incomplete")
        matches=[e for e in page["entries"] if e.get("name","").casefold()==name.casefold()]
        if matches:
            if matches[0].get(".tag")!="folder":
                raise RuntimeError("Folder path occupied by file")
        else:
            api("files/create_folder_v2",{"path":folder,"autorename":False})
        print("Folder ready: "+folder,flush=True)
    usage=api("users/get_space_usage")
    print(f"Quota: {usage['used']}/{usage['allocation'].get('allocated')}",flush=True)
    # Do not transfer or delete yet: the previous archive is outside the
    # app sandbox and the newly proposed physical destination is distinct.
    print("APP_STRUCTURE_READY",flush=True)
    return

if __name__=="__main__":
    main()
