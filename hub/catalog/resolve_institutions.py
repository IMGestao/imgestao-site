import argparse
import json
import os
import re
import time
import unicodedata
from contextvars import ContextVar
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

CATALOG = Path(__file__).with_name("institutions.json")

ROR_API = "https://api.ror.org/v2/organizations"
OPENALEX_API = "https://api.openalex.org/institutions"


ROR_ID = re.compile(r"0[0-9a-hj-km-np-tv-z]{6}[0-9]{2}")
_budget = ContextVar("request_budget", default=None)


def normalize_name(name):
    name = unicodedata.normalize("NFKD", name.casefold())
    return re.sub(r"[\W_]+", "", name)


def short_id(value):
    return (value or "").rstrip("/").rsplit("/", 1)[-1]


def is_fia(name, country):
    return country == "BR" and normalize_name(name) in {
        "fia", "fundacaoinstitutodeadministracao", "fiabusinessschool",
        "fundacaoinstitutodeadministracaofia"
    }


def get_json(url, headers=None):
    for attempt in range(3):
        budget = _budget.get()
        if budget is not None:
            if budget[0] <= 0:
                raise RuntimeError("Limite de chamadas atingido")
            budget[0] -= 1
        try:
            request = Request(
                url,
                headers=headers or {}
            )

            with urlopen(request, timeout=30) as response:
                data = json.load(response)
                if not isinstance(data, dict):
                    raise ValueError("Resposta da API invalida")
                return data

        except HTTPError as exc:
            if exc.code not in (429, 500, 502, 503, 504):
                raise RuntimeError(f"HTTP {exc.code}") from None

            if attempt == 2:
                raise RuntimeError(f"HTTP {exc.code}") from None

            retry_after = exc.headers.get("Retry-After", "") if exc.headers else ""
            delay = max(5 * (attempt + 1), int(retry_after)) if retry_after.isdigit() else 5 * (attempt + 1)
            if delay > 120:
                raise RuntimeError("Reagendar conforme Retry-After") from None
            time.sleep(delay)

        except (URLError, TimeoutError, ConnectionError):
            if attempt == 2:
                raise RuntimeError("Falha de comunicacao") from None

            time.sleep(5 * (attempt + 1))


def resolve_ror(name, country):
    params = urlencode({"affiliation": name})

    headers = {"User-Agent": "IMKnowledgeHub/1.0"}

    client_id = os.environ.get("ROR_CLIENT_ID")

    if client_id:
        headers["Client-Id"] = client_id

    data = get_json(f"{ROR_API}?{params}", headers)

    matches = [
        item["organization"]
        for item in data.get("items", [])
        if item.get("chosen") is True
    ]

    if len(matches) != 1:
        # Search independently by name; never accept a fuzzy or ambiguous hit.
        search = urlencode({"query": '"'+name.replace('"', '')+'"',
                            "filter": f"locations.geonames_details.country_code:{country}"})
        candidates = get_json(f"{ROR_API}?{search}", headers)
        items = candidates.get("items", [])
        if candidates.get("number_of_results", len(items)) > len(items):
            raise ValueError("Pesquisa ROR incompleta; requer revisao")
        exact = {}
        for candidate in items:
            names = {normalize_name(n["value"]) for n in candidate.get("names", [])
                     if n.get("value")}
            countries = {loc.get("geonames_details", {}).get("country_code")
                         for loc in candidate.get("locations", [])}
            rid = short_id(candidate.get("id"))
            if (candidate.get("status") == "active" and country in countries
                    and normalize_name(name) in names and ROR_ID.fullmatch(rid)):
                exact[rid] = candidate
        if len(exact) != 1:
            raise ValueError("Correspondencia ROR inconclusiva")
        matches = list(exact.values())

    organization = matches[0]

    countries = {
        location.get("geonames_details", {}).get("country_code")
        for location in organization.get("locations", [])
    }

    if country not in countries:
        raise ValueError("Divergencia de pais no ROR")

    if organization.get("status") != "active":
        raise ValueError("Instituicao inativa")

    names = {
        normalize_name(item["value"])
        for item in organization.get("names", [])
        if item.get("value")
    }

    if normalize_name(name) not in names:
        raise ValueError("Nome institucional requer revisao")

    ror_id = short_id(organization["id"])
    if not ROR_ID.fullmatch(ror_id):
        raise ValueError("Identificador ROR invalido")
    return ror_id


def resolve_openalex(ror_id, country, name=None):
    headers = {"User-Agent": "IMKnowledgeHub/1.0"}

    api_key = os.environ.get("OPENALEX_API_KEY")

    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    data = get_json(
        f"{OPENALEX_API}/ror:{ror_id}",
        headers
    )

    if data.get("country_code") != country:
        raise ValueError("Divergencia de pais no OpenAlex")

    returned_ror = (data.get("ror") or "").rstrip("/").split("/")[-1]

    if returned_ror != ror_id:
        raise ValueError("Divergencia entre ROR e OpenAlex")

    openalex_id = data["id"].rstrip("/").split("/")[-1]

    if not re.fullmatch(r"I\d+", openalex_id):
        raise ValueError("Identificador OpenAlex invalido")

    official_name = data["display_name"]
    if not isinstance(official_name, str) or not official_name.strip():
        raise ValueError("Nome OpenAlex ausente")
    names = [official_name, *(data.get("display_name_alternatives") or []),
             *(data.get("display_name_acronyms") or [])]
    if name and normalize_name(name) not in {normalize_name(n) for n in names if isinstance(n, str)}:
        raise ValueError("Divergencia de nome no OpenAlex")
    return openalex_id, official_name


def resolve_institution(name, country):
    ror_id = resolve_ror(name, country)

    openalex_id, official_name = resolve_openalex(
        ror_id, country, name
    )

    return {
        "name": official_name,
        "country": country,
        "openalex_id": openalex_id,
        "ror": ror_id,
        "enabled": True
    }


def next_id(catalog):
    numbers = [
        int(item["id"].split("-")[-1])
        for item in catalog
    ]

    return f"INST-{max(numbers, default=0) + 1:03d}"


def is_duplicate(catalog, institution):
    return any(
        (
            (bool(institution.get("ror")) and short_id(item.get("ror")) == short_id(institution["ror"]))
            or (bool(institution.get("openalex_id")) and short_id(item.get("openalex_id")) == short_id(institution["openalex_id"]))
            or (
                item.get("country") == institution["country"]
                and normalize_name(item["name"])
                == normalize_name(institution["name"])
            )
        )
        for item in catalog
    )


def _process(entries, catalog):
    updated = list(catalog)
    report = []

    for line in entries.splitlines():

        if not line.strip():
            continue

        try:
            name, country = [
                part.strip()
                for part in line.split(";")
            ]

            country = country.upper()

            if not name or not re.fullmatch(r"[A-Z]{2}", country):
                raise ValueError("Entrada invalida")

            if is_fia(name, country):
                raise ValueError("FIA permanece desabilitada")
            if any(item.get("country") == country and normalize_name(item["name"]) == normalize_name(name)
                   for item in updated):
                report.append({"name": name, "country": country, "status": "duplicate"})
                continue
            institution = resolve_institution(name, country)
            if is_fia(institution["name"], country):
                raise ValueError("FIA permanece desabilitada")

            if is_duplicate(updated, institution):
                report.append({
                    "name": name,
                    "status": "duplicate"
                })
                continue

            institution["id"] = next_id(updated)

            updated.append(institution)

            report.append({
                **institution,
                "status": "validated"
            })

        except (ValueError, KeyError, RuntimeError, TypeError, AttributeError) as exc:
            report.append({
                "input": line,
                "status": "review",
                "reason": str(exc)
            })

    return updated, report


def process(entries, catalog, max_calls=200):
    if not 1 <= max_calls <= 1000:
        raise ValueError("Limite de chamadas deve estar entre 1 e 1000")
    token = _budget.set([max_calls])
    try:
        return _process(entries, catalog)
    finally:
        _budget.reset(token)


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)

    parser.add_argument("--max-calls", type=int, default=200)
    parser.add_argument("--input-file", action="store_true", help="Interpretar --input como caminho de arquivo")
    args = parser.parse_args()

    catalog = json.loads(
        CATALOG.read_text(encoding="utf-8")
    )

    entries = Path(args.input).read_text(encoding="utf-8-sig") if args.input_file else args.input
    updated, report = process(entries, catalog, args.max_calls)

    output = Path(args.output)
    if (output / "institutions.json").resolve() == CATALOG.resolve():
        parser.error("A proposta nao pode sobrescrever o catalogo original")
    output.mkdir(parents=True, exist_ok=True)

    (output / "institutions.json").write_text(
        json.dumps(updated, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8"
    )

    (output / "registration-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8"
    )

    (output / "registration-review.json").write_text(
        json.dumps([item for item in report if item["status"] == "review"], ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
