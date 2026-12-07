#!/usr/bin/env python3
"""Add new ORCID works to _data/publications.yml.

Reads the public ORCID record, keeps works that have a DOI, and skips any
DOI already linked in _data/publications.yml or listed in
scripts/orcid-ignore.txt. Each new work is formatted from Crossref (authors,
journal, volume, pages) and added at the top of the right section:
journal articles -> articles, preprints -> working_papers, other types -> reports.

Only the Python standard library is used. Run from the repository root:
    python scripts/orcid_sync.py
Prints the number of new entries; writes nothing if there are none.
"""
import json
import os
import re
import sys
import urllib.parse
import urllib.request

ORCID_ID = os.environ.get("ORCID_ID", "0000-0002-1313-541X")
DATA_FILE = "_data/publications.yml"
IGNORE_FILE = "scripts/orcid-ignore.txt"
FIXTURES = os.environ.get("ORCID_SYNC_FIXTURES")  # test mode: read JSON from this folder
USER_AGENT = "marco-delacruz.github.io publication sync (mailto:marco.delacruzs@kuleuven.be)"


def get_json(url, fixture_name):
    if FIXTURES:
        path = os.path.join(FIXTURES, fixture_name)
        if not os.path.exists(path):
            return None
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except Exception as e:  # a missing Crossref record should not stop the run
        print(f"warning: {url}: {e}", file=sys.stderr)
        return None


def norm_doi(doi):
    doi = doi.strip().lower()
    doi = re.sub(r"^(https?://)?(dx\.)?doi\.org/", "", doi)
    return urllib.parse.unquote(doi)


def known_dois(text):
    found = set()
    for m in re.finditer(r"10\.\d{4,9}/[^\s\"'<>]+", text):
        found.add(norm_doi(m.group(0)).rstrip(".,;"))
    return found


def orcid_works():
    data = get_json(f"https://pub.orcid.org/v3.0/{ORCID_ID}/works", "orcid.json")
    if data is None:
        sys.exit("error: could not read the ORCID record")
    works = []
    for group in data.get("group", []):
        summary = (group.get("work-summary") or [None])[0]
        if not summary:
            continue
        ids = (summary.get("external-ids") or {}).get("external-id") or []
        dois = [i.get("external-id-value") for i in ids
                if (i.get("external-id-type") or "").lower() == "doi"
                and (i.get("external-id-relationship") or "self") == "self"
                and i.get("external-id-value")]
        if not dois:
            continue
        title = ((summary.get("title") or {}).get("title") or {}).get("value", "")
        year = (((summary.get("publication-date") or {}).get("year")) or {}).get("value", "")
        journal = (summary.get("journal-title") or {}).get("value", "")
        works.append({"doi": norm_doi(dois[0]), "type": summary.get("type", ""),
                      "title": title, "year": year, "journal": journal})
    return works


def initials(given):
    parts = re.split(r"[\s.]+", given.strip())
    out = []
    for p in parts:
        if not p:
            continue
        out.append("-".join(s[0].upper() + "." for s in p.split("-") if s))
    return " ".join(out)


def author_list(authors):
    names = []
    for a in authors:
        if a.get("family"):
            names.append(a["family"] + (", " + initials(a["given"]) if a.get("given") else ""))
        elif a.get("name"):
            names.append(a["name"])
    if len(names) <= 1:
        return "".join(names)
    if len(names) == 2:
        return f"{names[0]}, & {names[1]}"
    return ", ".join(names[:-1]) + ", & " + names[-1]


def crossref_year(msg):
    for key in ("published-print", "published-online", "issued", "posted", "created"):
        parts = (msg.get(key) or {}).get("date-parts") or [[None]]
        if parts and parts[0] and parts[0][0]:
            return str(parts[0][0])
    return ""


def clean(s):
    s = re.sub(r"<[^>]+>", "", s or "")  # Crossref titles sometimes contain markup
    return re.sub(r"\s+", " ", s).strip()


def entry_for(work):
    msg = (get_json("https://api.crossref.org/works/" + urllib.parse.quote(work["doi"]),
                    "crossref_" + re.sub(r"[^a-z0-9]", "_", work["doi"]) + ".json") or {}).get("message", {})
    title = clean((msg.get("title") or [""])[0]) or clean(work["title"])
    if title and not title.endswith((".", "?", "!")):
        title += "."
    year = crossref_year(msg) or work["year"]
    authors = author_list(msg.get("author") or [])
    venue = clean((msg.get("container-title") or [""])[0]) or clean(work["journal"])
    kind = msg.get("type") or work["type"]

    details = (authors + " " if authors else "") + (f"({year})." if year else "")
    if kind in ("posted-content", "preprint"):
        section = "working_papers"
        details += " Preprint" + (f" · {venue}" if venue else "")
    else:
        section = "articles" if kind in ("journal-article", "") else "reports"
        if venue:
            details += f" {venue}"
            vol, issue = msg.get("volume"), msg.get("issue")
            pages = msg.get("page") or msg.get("article-number")
            if vol:
                details += f", {vol}" + (f"({issue})" if issue else "")
            if pages:
                details += f", {pages.replace('-', '–')}"
            details += "."
    return section, {"title": title, "link": "https://doi.org/" + work["doi"], "details": details.strip()}


def q(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def insert(text, section, e):
    block = f"  - title: {q(e['title'])}\n    link: {q(e['link'])}\n    details: {q(e['details'])}\n\n"
    m = re.search(rf"^{section}:[ \t]*\n", text, re.M)
    if not m:
        return text.rstrip("\n") + f"\n\n{section}:\n" + block
    return text[:m.end()] + block + text[m.end():]


def main():
    with open(DATA_FILE, encoding="utf-8") as f:
        text = f.read()
    skip = known_dois(text)
    if os.path.exists(IGNORE_FILE):
        with open(IGNORE_FILE, encoding="utf-8") as f:
            skip |= {norm_doi(l.split("#")[0]) for l in f if l.split("#")[0].strip()}

    added = []
    for work in orcid_works():
        if work["doi"] in skip:
            continue
        skip.add(work["doi"])
        section, e = entry_for(work)
        text = insert(text, section, e)
        added.append(f"- **{e['title']}** → `{section}`  \n  {e['details']}  \n  {e['link']}")

    if added:
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            f.write(text)
        with open("orcid-sync-summary.md", "w", encoding="utf-8") as f:
            f.write("\n".join(added) + "\n")
    print(len(added))


if __name__ == "__main__":
    main()
