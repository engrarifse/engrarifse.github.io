"""Keeps index.html up to date. Only the Python standard library is needed.

New public repositories come into the project table, new papers from ORCID come into the publications.
Everything between two marks in index.html is written by this program, all other text is written by hand.
If a service does not answer, that part of the page stays as it is.
"""
import html
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

USER = "engrarifse"
ORCID = "0009-0001-1901-5208"
SINCE = "2026-12-01"                                    # older repositories stay out, if the page does not link to them already
HIDE = {"engrarifse", "engrarifse.github.io"}           # public repositories that are not projects
PAPERS = ["10.4018/ijiit.2015100101", "10.1109/isiea.2011.6108678"]      # always on the page, also without ORCID
PAPER_TYPES = {"journal-article", "conference-paper", "book-chapter", "preprint", "book", "dissertation-thesis"}
PAGE = Path(__file__).parent / "index.html"


class NoAnswer(Exception):
    """A service did not answer, so its part may not be changed."""


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "portfolio-page", "Accept": "application/json"})
    if url.startswith("https://api.github.com/") and (token := os.environ.get("GITHUB_TOKEN")):      # GitHub makes this token for each run
        request.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(request, timeout=30) as answer:
            return json.load(answer)
    except (urllib.error.URLError, TimeoutError, ValueError) as error:
        raise NoAnswer(f"{url}: {error}") from error


def safe(text):
    return html.escape(" ".join(re.sub(r"<[^>]+>", "", text or "").split()), quote=True)


def replace(page, name, text):
    """Writes text between <!-- name:start --> and <!-- name:end -->."""
    pattern = rf"(<!-- {name}:start -->).*?(<!-- {name}:end -->)"
    page, found = re.subn(pattern, lambda m: m[1] + text + m[2], page, flags=re.S)
    if found != 1:
        raise SystemExit(f"index.html needs the marks for {name} exactly once")
    return page


# ---------- projects

def repositories(get, by_hand):
    out, number = [], 1
    while True:
        part = get(f"https://api.github.com/users/{USER}/repos?per_page=100&page={number}")
        out += part
        if len(part) < 100:
            break
        number += 1
    # GitHub says size 0 for some time after the first push. A repository is only empty if it has no language either.
    out = [r for r in out if not (r["fork"] or r["archived"] or r["private"] or r["size"] == 0 and not r.get("language") or r["name"] in HIDE or (r["created_at"][:10] < SINCE and r["name"] not in by_hand))]
    if not out:
        raise NoAnswer("GitHub shows no project")
    return sorted(out, key=lambda r: r["created_at"], reverse=True)


def update_projects(page, get):
    by_hand = set(re.findall(rf"https://github\.com/{USER}/([\w.-]+)", replace(page, "new-projects", "")))
    public = repositories(get, by_hand)
    rows = []
    for repo in public:
        if repo["name"] not in by_hand:
            title = repo["name"].replace("-", " ")
            rows.append(f'\n            <tr><th scope="row"><a href="https://github.com/{USER}/{repo["name"]}">{safe(title[0].upper() + title[1:])}</a></th>'
                        f'<td>{safe(repo["description"]) or "See the project page."}</td><td>New, results are on the project page.</td></tr>')
    page = replace(page, "new-projects", "".join(rows) + "\n            ")
    for name in sorted(by_hand - {r["name"] for r in public}):
        print(f"::warning::The page links to {name}, but there is no public repository with this name")
    return replace(page, "count", str(len(public)))


# ---------- publications

def orcid_dois(get):
    """DOI numbers of the papers that are public on ORCID."""
    out = []
    for group in get(f"https://pub.orcid.org/v3.0/{ORCID}/works").get("group", []):
        if not any(w.get("type") in PAPER_TYPES for w in group["work-summary"]):
            continue
        for number in (group.get("external-ids") or {}).get("external-id") or []:
            if number["external-id-type"] == "doi":
                out.append(re.sub(r"^https?://(dx\.)?doi\.org/", "", number["external-id-value"].strip().lower()))
                break
    return out


def paper(doi, get):
    """(year, HTML) of one paper, with the data that the publisher gave to Crossref."""
    data = get("https://api.crossref.org/works/" + urllib.parse.quote(doi, safe=""))["message"]
    names = []
    for author in data.get("author", []):
        given, family = author.get("given", ""), author.get("family", author.get("name", ""))
        letters = " ".join(f"{part[0]}." for part in re.split(r"[\s.]+", given) if part)
        name = safe(f"{letters} {family}".strip())
        names.append(f"<strong>{name}</strong>" if family.lower() == "rahman" and letters in ("A.", "M. A.") else name)
    year = data["issued"]["date-parts"][0][0]
    place = safe((data.get("container-title") or [""])[0])
    volume, issue, pages = data.get("volume"), data.get("issue"), data.get("page")
    details = f" {safe(volume)}{f'({safe(issue)})' if issue else ''}" if volume else ""
    pages = f", {safe(pages).replace('-', '–')}" if pages else ""
    return year, f'{", ".join(names)}. <a href="https://doi.org/{safe(data["DOI"])}">{safe(data["title"][0])}</a>. {place}{details}{pages}, {year}.'


def update_papers(page, get):
    """Papers that are written by hand stay as they are. Only new ones from ORCID are added."""
    by_hand = replace(page, "new-papers", "").lower()
    new = []
    for doi in dict.fromkeys(orcid_dois(get)):
        if doi in PAPERS or f"doi.org/{doi}" in by_hand:
            continue
        try:
            new.append(paper(doi, get))
        except (NoAnswer, KeyError, IndexError, TypeError) as error:
            raise NoAnswer(f"no data for {doi}: {error}") from error
    new.sort(key=lambda p: p[0], reverse=True)
    return replace(page, "new-papers", "".join(f"\n            <li>{text}</li>" for _, text in new) + "\n            ")


def main(path=PAGE, get=fetch):
    old = page = path.read_text(encoding="utf-8")
    for name, step in (("projects", update_projects), ("papers", update_papers)):
        try:
            page = step(page, get)
        except NoAnswer as error:
            print(f"::warning::The {name} stay as they are. {error}")
    if page == old:
        print("Nothing new")
    else:
        path.write_text(page, encoding="utf-8", newline="\n")
        print("index.html written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
