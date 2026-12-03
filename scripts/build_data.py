"""Génère data/episodes.js à partir de sources ouvertes, sans clé d'API.

Sources :
- TVmaze      : liste des épisodes, dates de diffusion, captures d'écran
- JustWatch   : titres et résumés français, liens directs Disney+ par épisode
- Wikidata    : titres français de secours et identifiants IMDb
- IMDb        : notes et nombre de votes (jeu de données public title.ratings)

data/disney-links.json ({"S04E12": "https://..."}) permet de corriger un lien
Disney+ à la main : il a la priorité sur JustWatch.

Usage : python scripts/build_data.py
"""

import csv
import datetime as dt
import gzip
import io
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "episodes.js"
UA = {"User-Agent": "simpsons-random-site/1.0 (personal static site)"}

TVMAZE_SHOW = 83                       # The Simpsons sur TVmaze
WIKIDATA_SHOW = "Q886"                 # The Simpsons sur Wikidata
JUSTWATCH_PATH = "/fr/serie/les-simpson"
JUSTWATCH_API = "https://apis.justwatch.com/graphql"


def fetch(url, binary=False, body=None):
    headers = dict(UA)
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=120) as r:
        raw = r.read()
    return raw if binary else json.loads(raw)


def key(season, number):
    return f"S{int(season):02d}E{int(number):02d}"


def tvmaze_episodes():
    today = dt.date.today().isoformat()
    out = {}
    for ep in fetch(f"https://api.tvmaze.com/shows/{TVMAZE_SHOW}/episodes"):
        if ep.get("type") != "regular" or not ep.get("number"):
            continue
        if not ep.get("airdate") or ep["airdate"] > today:
            continue  # pas encore diffusé
        out[key(ep["season"], ep["number"])] = {
            "s": ep["season"],
            "e": ep["number"],
            "en": ep["name"],
            "date": ep["airdate"],
            "img": (ep.get("image") or {}).get("original"),
        }
    return out


def justwatch():
    """Titres, résumés et liens Disney+ par épisode, depuis le catalogue français."""
    def gql(query, variables):
        r = fetch(JUSTWATCH_API, body={"query": query, "variables": variables})
        if r.get("errors"):
            raise RuntimeError(r["errors"])
        return r["data"]

    show = gql("""query($path: String!) { urlV2(fullPath: $path) { node {
        ... on Show { seasons { id content(country: FR, language: "fr") { seasonNumber } } } } } }""",
               {"path": JUSTWATCH_PATH})["urlV2"]["node"]

    episodes_query = """query($id: ID!) { node(id: $id) { ... on Season { episodes {
        content(country: FR, language: "fr") { episodeNumber title shortDescription }
        offers(country: FR, platform: WEB) { deeplinkURL(platform: IOS) package { technicalName } }
    } } } }"""

    out = {}
    for season in show["seasons"]:
        s = season["content"]["seasonNumber"]
        if not s:
            continue  # épisodes spéciaux
        try:
            eps = gql(episodes_query, {"id": season["id"]})["node"]["episodes"]
        except Exception as exc:
            print(f"  JustWatch saison {s} ignorée : {exc}")
            continue
        for ep in eps:
            c = ep["content"]
            link = next((o["deeplinkURL"] for o in ep.get("offers") or []
                         if o["package"]["technicalName"] == "disneyplus"
                         and (o.get("deeplinkURL") or "").startswith("https://www.disneyplus.com/play/")),
                        None)
            out[key(s, c["episodeNumber"])] = {
                "title": c.get("title"),
                "syn": c.get("shortDescription"),
                "disney": link,
            }
        time.sleep(0.3)  # rester poli avec l'API
    return out


def wikidata_titles():
    query = f"""
    SELECT ?season ?num ?fr ?imdb WHERE {{
      ?ep wdt:P179 wd:{WIKIDATA_SHOW}; wdt:P31/wdt:P279* wd:Q21191270;
          p:P4908 ?st.
      ?st ps:P4908 ?s; pq:P1545 ?num.
      ?s p:P179 ?ss. ?ss pq:P1545 ?season.
      OPTIONAL {{ ?ep wdt:P345 ?imdb }}
      OPTIONAL {{ ?ep rdfs:label ?fr FILTER(lang(?fr) = 'fr') }}
    }}"""
    url = "https://query.wikidata.org/sparql?format=json&query=" + urllib.parse.quote(query)
    out = {}
    for b in fetch(url)["results"]["bindings"]:
        try:
            k = key(b["season"]["value"], b["num"]["value"])
        except ValueError:
            continue
        row = out.setdefault(k, {})
        if "fr" in b:
            row.setdefault("fr", b["fr"]["value"])
        if "imdb" in b:
            row.setdefault("imdb", b["imdb"]["value"])
    return out


def imdb_ratings(ids):
    raw = fetch("https://datasets.imdbws.com/title.ratings.tsv.gz", binary=True)
    out = {}
    with gzip.open(io.BytesIO(raw), "rt", encoding="utf-8") as f:
        for row in csv.reader(f, delimiter="\t"):
            if row[0] in ids:
                out[row[0]] = (float(row[1]), int(row[2]))
    return out


def clean(text):
    if not text:
        return ""
    text = re.sub(r"\s+", " ", text.replace("'", "’")).strip()
    if text.count('"') % 2 or (text.startswith('"') and text.endswith('"')):
        text = text.strip('"').strip()  # guillemets orphelins ou qui entourent tout le texte
    text = re.sub(r'"([^"]*)"', r"« \1 »", text)
    return re.sub(r"\.{3}$", "…", text)


def shorten(text, limit=230):
    """Garde un résumé court : coupe à la fin d'une phrase, sinon à un mot."""
    if len(text) <= limit:
        return text
    cut = text[:limit]
    end = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
    if end >= limit * 0.5:
        return cut[:end + 1]
    return cut[:cut.rfind(" ")].rstrip(" ,;:") + "…"


def main():
    print("TVmaze…")
    eps = tvmaze_episodes()
    print(f"  {len(eps)} épisodes diffusés")

    print("JustWatch…")
    jw = justwatch()
    print(f"  {len(jw)} épisodes, {sum(1 for v in jw.values() if v['disney'])} liens Disney+")

    print("Wikidata…")
    wd = wikidata_titles()
    print(f"  {len(wd)} épisodes avec données")

    print("IMDb…")
    ratings = imdb_ratings({v["imdb"] for v in wd.values() if "imdb" in v})
    print(f"  {len(ratings)} notes trouvées")

    links_file = ROOT / "data" / "disney-links.json"
    links = json.loads(links_file.read_text("utf-8")) if links_file.exists() else {}

    result = []
    for k in sorted(eps, key=lambda k: (eps[k]["s"], eps[k]["e"])):
        ep, w, j = eps[k], wd.get(k, {}), jw.get(k, {})
        item = {
            "id": k,
            "s": ep["s"],
            "e": ep["e"],
            "t": clean(j.get("title") or w.get("fr") or ep["en"]),
            "en": ep["en"],
            "y": int(ep["date"][:4]),
        }
        if j.get("syn"):
            item["syn"] = shorten(clean(j["syn"]))
        r = ratings.get(w.get("imdb"))
        if r:
            item["r"], item["v"] = r
        if ep["img"]:
            item["img"] = ep["img"]
        if w.get("imdb"):
            item["imdb"] = w["imdb"]
        link = links.get(k) or j.get("disney")
        if link:
            item["d"] = link
        result.append(item)

    OUT.parent.mkdir(exist_ok=True)
    # Fichier JS plutôt que JSON : chargé par une balise <script>, il marche
    # aussi quand on ouvre index.html directement depuis le disque (file://).
    payload = json.dumps(result, ensure_ascii=False, separators=(",", ":"))
    OUT.write_text(f"window.EPISODES={payload};\n", "utf-8")

    missing = lambda f: sum(1 for x in result if f not in x)
    print(f"\n{len(result)} épisodes écrits dans {OUT.relative_to(ROOT)}")
    print(f"  sans titre FR    : {sum(1 for x in result if x['t'] == clean(x['en']))}")
    print(f"  sans résumé      : {missing('syn')}")
    print(f"  sans lien Disney+: {missing('d')}")
    print(f"  sans note        : {missing('r')}")
    print(f"  sans image       : {missing('img')}")


if __name__ == "__main__":
    main()
