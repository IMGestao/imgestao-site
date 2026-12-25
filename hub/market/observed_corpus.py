"""Observed publication trends, not unique events or complete editorial coverage."""
from collections import defaultdict
from datetime import date, datetime, timezone
from hashlib import sha256
from urllib.parse import urlsplit
from hub.market.news_corpus import canonical_url, classify_topic, TERMS, CorpusBlocked

VERSION = "im-observed-publications-v2"

def build_observed(month, catalog, coverage, metadata, *, date_basis="gal_index_date"):
    """Coverage: source -> {status, evidence, rights_evidence}.
    status is observed (query succeeded), unavailable, or not_attempted.
    Each observed source must declare the UTC dates successfully queried (days).
    Metadata: existing NewsMetadata records; use detected_at for GAL index date
    (mixed publication/detection), never label that value editorial publication.
    A missing/unauthorized source remains null, never blocks other sources.
    """
    import re
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month) or date_basis not in ("gal_index_date","publication_month"):
        raise ValueError("invalid scope")
    if set(coverage)-set(catalog):
        raise ValueError("unknown coverage source")
    rows = {}
    covered_days = {}
    grouped = defaultdict(list)
    for source in catalog:
        c = coverage.get(source, {})
        status = c.get("status","not_attempted")
        if status not in ("observed","unavailable","not_attempted"):
            raise ValueError("invalid coverage status")
        days = c.get("days", [])
        if not isinstance(days, (list, tuple)) or len(set(days)) != len(days) or any(type(d) is not date or d.strftime("%Y-%m") != month for d in days):
            raise ValueError("invalid observed days")
        if status != "observed" and days:
            raise ValueError("unavailable source cannot have observed days")
        usable = status=="observed" and bool(days) and bool(str(c.get("evidence") or "").strip()) and bool(str(c.get("rights_evidence") or "").strip())
        covered_days[source] = set(days) if usable else set()
        rows[source] = {"month":month,"source":source,"coverage":"observed" if usable else
            ("rights_or_evidence_pending" if status=="observed" else status),
            "total":0 if usable else None,
            "themes":{t:0 if usable else None for t in TERMS},
            "unclassified":0 if usable else None,"excluded_records":0,
            "observedDays":sorted(d.isoformat() for d in covered_days[source])}
    for item in metadata:
        if item.source not in catalog:
            raise ValueError("unknown journalism source")
        r = rows[item.source]
        if r["total"] is None:
            continue
        try:
            if item.content_kind in ("sponsored","non_journalism") or not item.provenance.strip():
                raise ValueError("ineligible")
            if date_basis=="gal_index_date":
                if not isinstance(item.detected_at,datetime) or item.detected_at.utcoffset() is None:
                    raise ValueError("missing index time")
                day=item.detected_at.astimezone(timezone.utc).date()
            else:
                if item.publication_basis not in ("publisher_metadata","licensed_archive_publication_metadata") or not item.publication_evidence.strip() or item.published_on is None:
                    raise ValueError("missing publication evidence")
                day=item.published_on
            if day.strftime("%Y-%m") != month:
                continue
            if day not in covered_days[item.source]:
                raise ValueError("outside observed window")
            url=canonical_url(item.url)
            host=urlsplit(url).hostname
            if not any(host==h or host.endswith("."+h) for h in catalog[item.source].hosts):
                raise ValueError("source host mismatch")
        except (ValueError, CorpusBlocked, AttributeError, TypeError):
            r["excluded_records"]+=1
            continue
        # Never collapse distinct publishers or different articles with the same title.
        grouped[(item.source,url)].append(item)
    publications=[]
    for (source,url),items in sorted(grouped.items()):
        topic=classify_topic(items)
        # Ambiguous candidates are not approved thematic incidences.
        themes=tuple(sorted({topic.primary,*topic.secondary})) if topic.primary else ()
        row=rows[source]
        row["total"]+=1
        row["unclassified"]+=int(not themes)
        for theme in themes:
            row["themes"][theme]+=1
        publications.append({"id":"publication:"+sha256((source+"\0"+url).encode()).hexdigest(),
            "source":source,"url":url,"themes":themes,"status":topic.status})
    return {"method":VERSION,"countBasis":"publication_per_source","dateBasis":date_basis,
        "rows":list(rows.values()),"publications":publications,
        "coverageBasis":"observed_index_not_editorial_census","publishable":False}
