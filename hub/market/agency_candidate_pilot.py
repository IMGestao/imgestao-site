"""Candidate-agency pilot. No BigQuery, no source activation and no public articles."""
import datetime as dt
import gzip
import hashlib
import io
import json
import os
import re
from collections import Counter, defaultdict
from html.parser import HTMLParser
from urllib.error import HTTPError
from urllib.parse import urlsplit, urljoin, urldefrag
from urllib.robotparser import RobotFileParser

from hub.market.agency_query import agency_scope
from hub.market.public_metadata import Fetcher, FeedLinks, allowed_url, parse_xml, MAX_XML, USER_AGENT
from hub.market.r2_market_cutover import ARTIFACTS, build_store, assert_ready, create_verified, sha
from hub.market.news_contract import normalize

from pathlib import Path
CANDIDATES = json.loads((Path(__file__).with_name("agency_candidates_2026.json")).read_text())
PREFIX = "silver/market/agency-candidates/2026-pilot-v1/"
TARGET = 30
MAX_TOTAL_REQUESTS = 144
MAX_TOTAL_BYTES = 80 * 1024**2
MAX_GAL_EXPANDED = 24 * 1024**2
# Published archive convention; two fixed windows per quarter, independent of article outcome.
SLOTS = tuple(f"2026{m:02}010{h}0100" for m in (1,3,6,9,11,12) for h in (0,6))
# More representative midday slots; do not assume full-day coverage.
SLOTS += tuple(f"2026{m:02}01120100" for m in (1,3,6,9,11,12))

def agency_def(spec):
    return spec[0],spec[1],tuple(spec[3]),tuple(spec[4])

def catalog_counts(report):
    if not isinstance(report.get("all_hosts"),list):
        raise ValueError("missing monthly host inventory")
    out = {}
    for spec in CANDIDATES:
        code,_,_,domains,*_ = spec
        matched = [r for r in report["all_hosts"] if agency_scope(r.get("host"), "", agency_def(spec)) == "direct_domain"]
        out[code] = dict(hosts=len(matched), domain_url_pairs=sum(int(r["distinct_urls"]) for r in matched),
                         with_title=sum(int(r.get("with_title",0)) for r in matched),
                         candidate_pairs=sum(int(r.get("candidate_urls",0)) for r in matched),
                         observed_days_max=max((int(r.get("observed_days",0)) for r in matched),default=0),
                         hosts_matched=sorted(r["host"] for r in matched))
    return out

class Budget:
    def __init__(self):
        self.requests=0
        self.bytes=0
    def reader(self, maximum):
        return Reader(self,maximum)

class Reader(Fetcher):
    def __init__(self,budget,maximum):
        super().__init__()
        self.budget=budget
        self.maximum=maximum
    def fetch(self,url,domains,limit=MAX_XML):
        if self.calls>=self.maximum or self.budget.requests>=MAX_TOTAL_REQUESTS or self.budget.bytes>=MAX_TOTAL_BYTES:
            raise RuntimeError("pilot budget exhausted")
        before=(self.calls,self.bytes)
        try:
            return super().fetch(url,domains,min(limit,MAX_TOTAL_BYTES-self.budget.bytes))
        finally:
            self.budget.requests+=self.calls-before[0]
            self.budget.bytes+=self.bytes-before[1]

def failure(exc):
    if isinstance(exc,HTTPError): return f"http_{exc.code}"
    return type(exc).__name__

class ArticleLinks(HTMLParser):
    """Listings only. Capture anchor text associated with headings, not article bodies."""
    def __init__(self):
        super().__init__()
        self.heading=0
        self.href=None
        self.parts=[]
        self.in_heading=False
        self.links=[]
        self.feed_links=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag in ("h1","h2","h3","h4"):
            self.heading+=1
            if self.href:self.in_heading=True
        if tag=="a":
            self.href=a.get("href")
            self.parts=[]
            self.in_heading=bool(self.heading)
        if tag=="link" and a.get("type","").lower() in ("application/rss+xml","application/atom+xml"):
            self.feed_links.append(a.get("href",""))
    def handle_data(self,data):
        if self.href:self.parts.append(data)
    def handle_endtag(self,tag):
        if tag=="a" and self.href:
            title=" ".join(" ".join(self.parts).split())
            if self.in_heading and len(title)>=18:self.links.append((self.href,title[:1200]))
            self.href=None
        if tag in ("h1","h2","h3","h4"):
            self.heading=max(0,self.heading-1)

def eligible(row,spec,method,observed=None,scope="direct_domain"):
    url=urldefrag(str(row.get("url") or "").strip())[0]
    try:host=urlsplit(url).hostname if url else None
    except ValueError:return None
    domains=tuple(spec[3]) if scope=="direct_domain" else ((host or "").lower(),)
    if not host or not allowed_url(url,domains) or len(host.split("."))<2 or not urlsplit(url).path.strip("/"):
        return None
    title=" ".join(str(row.get("title") or "").split())[:1200]
    if not title or len(title)<12:return None
    if not normalize(dict(url=url,title=title,publisher=host,source_id="candidate_agency",observed_at=observed or "2026-12-23T00:00:00Z"))["validation_status"]=="verified":
        return None
    published=row.get("published_at")
    return dict(url=url,title=title,publisher=host,scope=scope,method=method,published_at=published,
                observed_at=observed,has_description=bool(row.get("has_description")),
                has_author=bool(row.get("has_author")),language=row.get("language") if isinstance(row.get("language"),str) and re.fullmatch(r"[A-Za-z-]{2,15}",row["language"]) else None,
                publisher_categories=row.get("publisher_categories",[])[:10],
                archive_month=row.get("archive_month"),date_basis="publication" if published else ("index_observation" if method=="gdelt_gal" else "collection_observation") if observed else "unknown",
                candidate=True)

def collect_public(spec,budget):
    code,_,_,domains,_,feeds,pages,pattern=spec
    reader=budget.reader(9)
    report=dict(agency=code,channels=[],errors=[],rss_items=0,sitemap_items=0,listing_items=0)
    robots={}
    discovered=[]
    blocked=set()
    now=dt.datetime.now(dt.timezone.utc).isoformat()
    def get_robot(url):
        p=urlsplit(url); origin=f"{p.scheme}://{p.netloc}"
        if origin in blocked:raise PermissionError("origin paused")
        if origin not in robots:
            robots_url=origin+"/robots.txt"
            try:
                raw=reader.fetch(robots_url,domains,128*1024).decode("utf-8",errors="replace")
                if "<html" in raw.lower():raise ValueError("unexpected robots response")
            except HTTPError as exc:
                if exc.code not in (404,410):raise
                raw=""
            rp=RobotFileParser()
            rp.parse(raw.splitlines())
            if (rp.crawl_delay(USER_AGENT) or rp.crawl_delay("*") or 0)>1:
                raise PermissionError("crawl delay outside pilot")
            if rp.request_rate(USER_AGENT) or rp.request_rate("*"):
                rr=rp.request_rate(USER_AGENT) or rp.request_rate("*")
                if rr.seconds>rr.requests:raise PermissionError("request rate outside pilot")
            maps=[line.split(":",1)[1].strip() for line in raw.splitlines() if line.lower().startswith("sitemap:")]
            robots[origin]=(rp,maps[:2])
        return robots[origin]
    def fetch(url):
        rp,_=get_robot(url)
        if not rp.can_fetch(USER_AGENT,url):raise PermissionError("robots denied")
        import time
        time.sleep(max(0,1-(time.monotonic()-reader.last_call)))
        try:return reader.fetch(url,domains)
        except HTTPError as exc:
            if exc.code in (401,403,429,503):
                p=urlsplit(url);blocked.add(f"{p.scheme}://{p.netloc}")
            raise
    queue=[("rss",u,0) for u in feeds]+[("listing",u,0) for u in pages]
    visited=set()
    map_added=set()
    while queue and reader.calls<reader.maximum:
        kind,url,depth=queue.pop(0)
        if url in visited or not allowed_url(url,domains):continue
        visited.add(url)
        try:
            _,maps=get_robot(url)
            for u in maps:
                if u not in map_added:
                    map_added.add(u);queue.append(("sitemap",u,0))
            raw=fetch(url)
            if raw[:2]==b"\x1f\x8b":
                with gzip.GzipFile(fileobj=io.BytesIO(raw)) as f:raw=f.read(MAX_XML+1)
                if len(raw)>MAX_XML:raise ValueError("xml expansion limit")
            if kind=="listing":
                parser=ArticleLinks();parser.feed(raw.decode("utf-8",errors="replace"))
                month=re.search(r"/(2026)/(\d\d)(?:/|$)",urlsplit(url).path)
                rows=[]
                for link,title in parser.links:
                    loc=urljoin(url,link)
                    if re.search(pattern,urlsplit(loc).path):
                        rows.append(dict(url=loc,title=title,archive_month="-".join(month.groups()) if month else None))
                queue=[("rss",urljoin(url,u),0) for u in parser.feed_links[:2] if u]+queue
            else:
                rows,children=parse_xml(raw,kind)
                if depth<1:queue.extend((kind,u,depth+1) for u in children[:2])
            report[kind+"_items"]+=len(rows)
            report["channels"].append(dict(kind=kind,endpoint=url,status="read",items=len(rows)))
            for row in rows:
                # The observation is the collection time; do not invent publication dates.
                record=eligible(row,spec,kind,now)
                if record:discovered.append(record)
        except Exception as exc:
            state=failure(exc)
            report["channels"].append(dict(kind=kind,endpoint=url,status=state))
            report["errors"].append(state)
    report["requests"]=reader.calls
    report["bytes"]=reader.bytes
    report["usable"]=len({r["url"] for r in discovered})
    return discovered,report

def gal_rows(raw):
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as f:
        data=f.read(MAX_GAL_EXPANDED+1)
    if len(data)>MAX_GAL_EXPANDED:raise ValueError("archive expansion limit")
    rows=[json.loads(line) for line in data.splitlines() if line.strip()]
    if any(not isinstance(r,dict) or not isinstance(r.get("url"),str) or not isinstance(r.get("domain"),str) for r in rows):
        raise ValueError("GAL schema mismatch")
    return rows

def collect_gal(budget):
    reader=budget.reader(len(SLOTS))
    out=defaultdict(list);audit=[]
    for slot in SLOTS:
        url=f"https://data.gdeltproject.org/gdeltv3/gal/{slot}.gal.json.gz"
        try:
            rows=gal_rows(reader.fetch(url,("data.gdeltproject.org",),2*1024**2))
            stamp=dt.datetime.strptime(slot,"%Y%m%d%H%M%S").replace(tzinfo=dt.timezone.utc).isoformat()
            for r in rows:
                host=r["domain"]
                for spec in CANDIDATES:
                    scope=agency_scope(host,r.get("author") if isinstance(r.get("author"),str) else None,agency_def(spec))
                    if scope:
                        # Domain must be from article URL; never confuse attribution with editorial origin.
                        row=dict(url=r["url"],title=r.get("title"),has_description=bool(r.get("desc") or r.get("description")),
                                 has_author=bool(r.get("author")),language=r.get("lang") or r.get("language"))
                        item=eligible(row,spec,"gdelt_gal",stamp,scope)
                        if item:out[spec[0]].append(item)
            audit.append(dict(slot=slot,status="read",rows=len(rows)))
        except Exception as exc:
            audit.append(dict(slot=slot,status=failure(exc)))
            if isinstance(exc,HTTPError) and exc.code in (401,403,429,503):break
    return out,audit

def select(rows):
    unique={}
    # Prefer explicit publication date and GAL metadata over listing-only candidates.
    for r in sorted(rows,key=lambda r:(not bool(r["published_at"]),r["method"]!="gdelt_gal",r["method"]=="listing",r["url"])):
        unique.setdefault(r["url"],r)
    # Stable, reproducible sampling, no event deduplication.
    ordered=sorted(unique.values(),key=lambda r:(not bool(r["published_at"]),r["method"]=="listing",hashlib.sha256(r["url"].encode()).hexdigest()))
    return ordered[:TARGET],len(unique)

def main():
    store=build_store();assert_ready(store)
    key=ARTIFACTS[1][1]
    data=store.read(key)
    if sha(data)!=ARTIFACTS[1][3]:raise ValueError("catalog hash mismatch")
    monthly=catalog_counts(json.loads(gzip.decompress(data)))
    print("CANDIDATE_GDELT_NOVEMBER",json.dumps({k:{a:b for a,b in v.items() if a!="hosts_matched"} for k,v in monthly.items()}),flush=True)
    budget=Budget()
    # Reuse the complete monthly catalog and public, bounded archive sampling; no BigQuery.
    gal,slots=collect_gal(budget)
    print("CANDIDATE_GAL_SLOTS",json.dumps(slots),flush=True)
    report=dict(schema=1,scope="14 candidates; publisher domains and verified exact author aliases; no activation",
                target_per_agency=TARGET,monthly_source=dict(key=key,sha256=sha(data),period="2026-11"),
                gal_slots=slots,agencies=[],publishable=False,bigquery_live_queries=0)
    for spec in CANDIDATES:
        code=spec[0]
        rows,channel=collect_public(spec,budget)
        selected,total=select(gal[code]+rows)
        counts=dict(sample=len(selected),eligible_candidates=total,with_title=sum(bool(r["title"]) for r in selected),
                    with_published_date=sum(bool(r["published_at"]) for r in selected),
                    with_observation=sum(bool(r["observed_at"]) for r in selected),
                    with_description_signal=sum(r["has_description"] for r in selected),
                    with_author_signal=sum(r["has_author"] for r in selected),
                    with_categories=sum(bool(r["publisher_categories"]) for r in selected),
                    by_method=dict(Counter(r["method"] for r in selected)),
                    gal_candidate_count=len({r["url"] for r in gal[code]}),
                    gal_direct=len({r["url"] for r in gal[code] if r["scope"]=="direct_domain"}),
                    gal_credit=len({r["url"] for r in gal[code] if r["scope"]=="explicit_credit"}))
        report["agencies"].append(dict(agency=code,country=spec[2],november=monthly[code],channel=channel,counts=counts,samples=selected))
        print("CANDIDATE_AGENCY",json.dumps(dict(agency=code,counts=counts,public={k:v for k,v in channel.items() if k!="channels"},
                     endpoints=[dict(kind=c["kind"],status=c["status"],items=c.get("items",0)) for c in channel["channels"]]),ensure_ascii=True),flush=True)
    assert len(report["agencies"])==14
    report.update(requests=budget.requests,downloaded_bytes=budget.bytes,sample_total=sum(a["counts"]["sample"] for a in report["agencies"]),
                  classifications_approved=False,rights_approved=False,source_activation=False)
    assert report["sample_total"]<=420 and budget.requests<=MAX_TOTAL_REQUESTS
    raw=gzip.compress(json.dumps(report,sort_keys=True,ensure_ascii=False).encode(),mtime=0)
    if len(raw)>2*1024**2:raise ValueError("report size ceiling")
    object_key=PREFIX+"runs/"+os.environ["GITHUB_RUN_ID"]+".json.gz"
    create_verified(store,object_key,raw)
    print("CANDIDATE_PILOT_VERIFIED",json.dumps(dict(agencies=14,samples=report["sample_total"],requests=budget.requests,
        bytes=budget.bytes,gal_slots_read=sum(s["status"]=="read" for s in slots),bigquery_live_queries=0,sha256=sha(raw),
        storage_bytes=len(raw),publishable=False)),flush=True)

if __name__=="__main__":main()
