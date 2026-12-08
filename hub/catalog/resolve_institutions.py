import argparse
import json
import os
import re
import time
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

CATALOG = Path(__file__).with_name("institutions.json")

ROR_API = "https://api.ror.org/v2/organizations"
OPENALEX_API = "https://api.openalex.org/institutions"


def normalize_name(name):
    return re.sub(r"[\W_]+", "", name.casefold())


def get_json(url, headers=None):
    for attempt in range(3):
        try:
            request = Request(
                url,
                headers=headers or {}
            )

            with urlopen(request, timeout=30) as response:
                return json.load(response)

        except HTTPError as exc:
            if exc.code not in (429, 500, 502, 503, 504):
                raise RuntimeError(f"HTTP {exc.code}") from None

            if attempt == 2:
                raise RuntimeError(f"HTTP {exc.code}") from None

            time.sleep(5 * (attempt + 1))

        except (URLError, TimeoutError):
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
        raise ValueError("Correspondencia ROR inconclusiva")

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

    return organization["id"].rstrip("/").split("/")[-1]


def resolve_openalex(ror_id, country):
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

    return openalex_id, data["display_name"]


def resolve_institution(name, country):
    ror_id = resolve_ror(name, country)

    openalex_id, official_name = resolve_openalex(
        ror_id, country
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
            item.get("ror") == institution["ror"]
            or item.get("openalex_id") == institution["openalex_id"]
            or (
                item.get("country") == institution["country"]
                and normalize_name(item["name"])
                == normalize_name(institution["name"])
            )
        )
        for item in catalog
    )


def process(entries, catalog):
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

            institution = resolve_institution(name, country)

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

        except (ValueError, KeyError, RuntimeError) as exc:
            report.append({
                "input": line,
                "status": "review",
                "reason": str(exc)
            })

    return updated, report


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)

    args = parser.parse_args()

    catalog = json.loads(
        CATALOG.read_text(encoding="utf-8")
    )

    updated, report = process(args.input, catalog)

    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)

    (output / "institutions.json").write_text(
        json.dumps(updated, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8"
    )

    (output / "registration-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8"
    )

    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
