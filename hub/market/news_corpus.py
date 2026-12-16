"""Canonical counts for independently validated journalism source-months."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from hashlib import sha256
from html import unescape
import re
import unicodedata
from urllib.parse import unquote_plus, urlsplit, urlunsplit

VERSION = "im-news-metadata-v1"
TRACKING_PARAMETERS = frozenset({
    "utm_id", "utm_source", "utm_medium", "utm_campaign", "utm_term",
    "utm_content", "utm_source_platform", "utm_creative_format", "utm_marketing_tactic",
    "gclid", "dclid", "fbclid", "msclkid", "mc_cid", "mc_eid",
})
HOSTNAME = re.compile(r"(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z](?:[a-z0-9-]{0,61}[a-z0-9])?")
MONTH = re.compile(r"\d{4}-(?:0[1-9]|1[0-2])")
INVALID_ESCAPE = re.compile(r"%(?![a-fA-F0-9]{2})")
PUBLICATION_BASES = frozenset({"publisher_metadata", "licensed_archive_publication_metadata"})
EQUIVALENCE_KINDS = frozenset({"publisher_canonical", "exact_content", "verified_syndication"})
EXCLUDED_KINDS = frozenset({"sponsored", "non_journalism"})

TERMS = {
    "inteligencia_artificial": (
        "artificial intelligence", "generative ai", "machine learning", "large language model",
        "inteligência artificial", "ia generativa", "aprendizado de máquina",
        "aprendizaje automático", "intelligence artificielle", "apprentissage automatique",
        "künstliche intelligenz", "maschinelles lernen", "人工知能", "機械学習", "生成ai",
        "人工智能", "机器学习",
    ),
    "ciberseguranca": (
        "cybersecurity", "cyber security", "ransomware", "cyberattack", "cyber attack",
        "cibersegurança", "segurança cibernética", "ciberseguridad", "ciberataque",
        "cybersécurité", "cyberattaque", "cybersicherheit", "cyber sicherheit",
        "サイバーセキュリティ", "ランサムウェア", "网络安全", "勒索软件",
    ),
    "automacao_robotica": (
        "robotics", "industrial robots", "industrial automation", "process automation",
        "robotic automation", "robótica", "robôs industriais", "automação industrial",
        "automação de processos", "automatización industrial", "robotique",
        "automatisation industrielle", "robotik", "industrielle automatisierung",
        "ロボット工学", "産業用ロボット", "机器人技术", "工业自动化",
    ),
}


class CorpusBlocked(ValueError):
    """Input lacks evidence or is inconsistent, so no count can be approved."""


@dataclass(frozen=True)
class JournalismSource:
    hosts: frozenset[str]


@dataclass(frozen=True)
class VerifiedSourceMonth:
    source: str
    month: str
    coverage_evidence: str
    metadata_rights_evidence: str


@dataclass(frozen=True)
class VerifiedCanonical:
    url: str
    evidence: str


@dataclass(frozen=True)
class NewsMetadata:
    source: str
    url: str
    published_on: date | None
    publication_basis: str
    publication_evidence: str
    provenance: str
    content_kind: str
    language: str | None = None
    title: str | None = None
    editorial_tags: tuple[str, ...] = ()
    detected_at: datetime | None = None
    supplied_canonical: VerifiedCanonical | None = None


@dataclass(frozen=True)
class VerifiedEquivalence:
    first_url: str
    second_url: str
    kind: str
    evidence: str


@dataclass(frozen=True)
class Observation:
    url: str
    metadata: NewsMetadata


@dataclass(frozen=True)
class TopicAssignment:
    primary: str | None
    secondary: tuple[str, ...]
    confidence: str
    status: str
    version: str = VERSION


@dataclass(frozen=True)
class CanonicalNews:
    id: str
    canonical_url: str
    observations: tuple[Observation, ...]
    equivalences: tuple[VerifiedEquivalence, ...]
    classification: TopicAssignment

    @property
    def sources(self) -> tuple[str, ...]:
        return tuple(sorted({row.metadata.source for row in self.observations}))


def canonical_url(value: str) -> str:
    """Normalize transport notation and remove only known marketing parameters."""
    if "\\" in value or any(char.isspace() or ord(char) < 32 or ord(char) == 127 for char in value):
        raise CorpusBlocked("invalid_url")
    if INVALID_ESCAPE.search(value):
        raise CorpusBlocked("invalid_url")

    try:
        parts = urlsplit(value)
        hostname, port = parts.hostname, parts.port
    except ValueError:
        raise CorpusBlocked("invalid_url") from None

    if (parts.scheme not in {"https", "http"} or parts.username is not None
            or not hostname or not HOSTNAME.fullmatch(hostname) or parts.netloc.endswith(":")):
        raise CorpusBlocked("invalid_url")
    if port is not None and port != (443 if parts.scheme == "https" else 80):
        hostname = f"{hostname}:{port}"
    query = "&".join(
        field for field in parts.query.split("&")
        if ";" in field or unquote_plus(field.partition("=")[0]) not in TRACKING_PARAMETERS
    )
    # Client-side publisher routes can carry article identifiers in a hash.
    fragment = parts.fragment if parts.fragment.startswith(("/", "!")) else ""
    return urlunsplit((parts.scheme, hostname, parts.path or "/", query, fragment))


def _normalized(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", unescape(text).casefold())
    letters = "".join(char for char in decomposed if not unicodedata.combining(char))
    return " ".join(re.sub(r"[\W_]+", " ", letters).split())


def _compile_terms(terms):
    phrases = sorted({_normalized(term) for term in terms}, key=lambda phrase: (-len(phrase), phrase))
    return re.compile("|".join(
        r"(?<!\w)" + re.escape(phrase) + r"(?!\w)" if phrase[0].isascii() else re.escape(phrase)
        for phrase in phrases
    ))


PATTERNS = {theme: _compile_terms(terms) for theme, terms in TERMS.items()}


def classify_topic(metadata) -> TopicAssignment:
    """Assign topic candidates using publication titles and editorial tags only."""
    scores = {theme: 0 for theme in TERMS}
    for item in metadata:
        title = _normalized(item.title or "")
        tags = tuple(_normalized(tag) for tag in item.editorial_tags)
        for theme, pattern in PATTERNS.items():
            hits = set(pattern.findall(title))
            title_score = min(4, 2 + len(hits)) if hits else 0
            tag_score = 2 if any(pattern.search(tag) for tag in tags) else 0
            scores[theme] = max(scores[theme], title_score + tag_score)

    ranked = sorted((theme for theme in scores if scores[theme]), key=lambda theme: (-scores[theme], theme))
    if not ranked:
        return TopicAssignment(None, (), "none", "unclassified")
    lead, *remaining = ranked
    tied = bool(remaining and scores[lead] == scores[remaining[0]])
    if scores[lead] < 3 or tied:
        return TopicAssignment(None, tuple(ranked), "low", "needs_review")
    confidence = "high" if scores[lead] >= 5 else "medium"
    return TopicAssignment(lead, tuple(remaining), confidence, "assigned")


def _verified_coverage(month, catalog, verified_months):
    if not MONTH.fullmatch(month) or not catalog:
        raise CorpusBlocked("invalid_edition_scope")
    verified_sources = set()
    for record in verified_months:
        if (record.source not in catalog or record.source in verified_sources or record.month != month
                or not record.coverage_evidence.strip() or not record.metadata_rights_evidence.strip()):
            raise CorpusBlocked("unverified_source_month")
        verified_sources.add(record.source)
    if verified_sources != set(catalog):
        raise CorpusBlocked("missing_verified_source_month")


def _eligible_records(month, catalog, metadata):
    by_url = defaultdict(set)
    for row in metadata:
        if row.source not in catalog:
            raise CorpusBlocked("unknown_journalism_source")
        if row.content_kind in EXCLUDED_KINDS:
            continue
        if row.content_kind != "editorial" or not row.provenance.strip():
            raise CorpusBlocked("unverified_editorial_provenance")
        if (type(row.published_on) is not date or row.publication_basis not in PUBLICATION_BASES
                or not row.publication_evidence.strip()):
            raise CorpusBlocked("unverified_publication_date")
        if f"{row.published_on:%Y-%m}" != month:
            continue
        observed_url = canonical_url(row.url)
        url = observed_url
        if row.supplied_canonical:
            if not row.supplied_canonical.evidence.strip():
                raise CorpusBlocked("unverified_equivalence")
            url = canonical_url(row.supplied_canonical.url)
        hosts = catalog[row.source].hosts
        if urlsplit(observed_url).hostname not in hosts or urlsplit(url).hostname not in hosts:
            raise CorpusBlocked("unverified_publisher_host")
        by_url[url].add(Observation(url, row))
    return by_url


def _observation_key(observation):
    row = observation.metadata
    supplied = row.supplied_canonical
    return (row.source, row.published_on, observation.url, row.provenance, row.url,
            row.publication_basis, row.publication_evidence, row.language is not None,
            row.language or "", row.title is not None, row.title or "", row.editorial_tags,
            str(row.detected_at), supplied is not None, supplied.url if supplied else "",
            supplied.evidence if supplied else "")


def build_corpus(month, catalog, verified_months, metadata, equivalences=()) -> tuple[CanonicalNews, ...]:
    """Require verification for every expected source before assembling a month."""
    _verified_coverage(month, catalog, verified_months)
    by_url = _eligible_records(month, catalog, metadata)
    claims = {}
    for url, observations in by_url.items():
        for observation in observations:
            if observation.metadata.supplied_canonical is None:
                continue
            observed_url = canonical_url(observation.metadata.url)
            if claims.setdefault(observed_url, url) != url:
                raise CorpusBlocked("conflicting_canonical_claims")

    aliases = {**{url: url for url in by_url}, **claims}
    parent = {url: url for url in by_url}

    def root(url):
        while parent[url] != url:
            parent[url] = parent[parent[url]]
            url = parent[url]
        return url

    def join(first, second):
        left, right = sorted((root(first), root(second)))
        parent[right] = left

    for observed, claimed in claims.items():
        if observed in parent:
            join(observed, claimed)

    links = set()
    for link in equivalences:
        first, second = sorted((canonical_url(link.first_url), canonical_url(link.second_url)))
        if (link.kind not in EQUIVALENCE_KINDS or not link.evidence.strip()
                or first not in aliases or second not in aliases):
            raise CorpusBlocked("unverified_equivalence")
        join(aliases[first], aliases[second])
        links.add(VerifiedEquivalence(first, second, link.kind, link.evidence))

    grouped = defaultdict(list)
    for url, observations in by_url.items():
        grouped[root(url)].extend(observations)
    evidence = defaultdict(list)
    for link in sorted(links, key=lambda link: (link.first_url, link.second_url, link.kind, link.evidence)):
        evidence[root(aliases[link.first_url])].append(link)

    preferred = defaultdict(list)
    for claimed_url in sorted(set(claims.values())):
        if claims.get(claimed_url, claimed_url) == claimed_url:
            preferred[root(claimed_url)].append(claimed_url)
    records = []
    for group, items in grouped.items():
        url = preferred[group][0] if preferred[group] else group
        observations = tuple(sorted(items, key=_observation_key))
        records.append(CanonicalNews(
            id="news:" + sha256(url.encode("utf-8")).hexdigest(),
            canonical_url=url,
            observations=observations,
            equivalences=tuple(evidence[group]),
            classification=classify_topic(row.metadata for row in observations),
        ))
    return tuple(sorted(records, key=lambda row: row.canonical_url))
