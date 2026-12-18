"""Build the academic homepage using the Python standard library."""
import json
from base64 import b64encode
import os
import re
import shutil
from datetime import date
from html import escape
from pathlib import Path
from string import Template
from tempfile import TemporaryDirectory
from urllib.parse import quote, unquote, urlsplit

ROOT = Path(__file__).resolve().parent
DESIGN = ROOT / "design"
STAR = '<sup class="corresponding" title="Corresponding author" aria-label="Corresponding author">*</sup>'
KEY = '<span class="author-key"><sup aria-hidden="true">*</sup> Corresponding author</span>'
ARROW = ('<svg aria-hidden="true" width="15" height="15" viewBox="0 0 16 16" '
         'fill="none" stroke="currentColor" stroke-width="1.6">'
         '<path d="m3.5 6 4.5 4.5L12.5 6"/></svg>')


def value(data, field):
    return str(data.get(field) or "").strip()


def field(data, key, required=False):
    text = value(data, key)
    if required and not text:
        raise ValueError(f"Fill in {key} in the editor.")
    return escape(text)


def url(text):
    parsed = urlsplit(text)
    if parsed.scheme not in ("https", "http") or not parsed.hostname or re.search(r"\s", text):
        raise ValueError(f"Enter a full web address beginning with https:// for {text!r}.")
    return escape(text)


def link(href, label, extra=""):
    return f'<a href="{href}" target="_blank" rel="noopener"{extra}>{label}</a>'


def media_url(root, dest, selected, extensions, *, embed=False):
    path = unquote(selected).removeprefix("/").removeprefix("assets/")
    relative = Path(path)
    if relative.is_absolute() or any(part.startswith(".") for part in relative.parts):
        raise ValueError("Choose a file from the media folder.")
    source = root / "media" / relative
    if (relative.suffix.lower() not in extensions or not source.is_file()
            or not source.resolve().is_relative_to((root / "media").resolve())
            or any(p.is_symlink() for p in [source, *source.parents] if p.is_relative_to(root))):
        raise ValueError(f"Select an existing media file of the correct type for {selected!r}.")
    if embed:
        # Keep the public preview in the page, without a separate portrait URL.
        format_name = relative.suffix.lower().lstrip(".")
        if format_name == "jpg":
            format_name = "jpeg"
        payload = b64encode(source.read_bytes()).decode("ascii")
        return f"data:image/{format_name};base64,{payload}"
    target = dest / "assets" / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)
    return "assets/" + quote(relative.as_posix())


def profile_fields(profile, root, dest):
    fields = {k: field(profile, k, True) for k in
              ("name", "school", "role", "email", "alt", "description")}
    fields["school_url"] = url(value(profile, "school_url"))
    korean = field(profile, "korean")
    fields["korean"] = f' <span class="korean" lang="ko">{korean}</span>' if korean else ""
    fields["cv"] = media_url(root, dest, value(profile, "cv"), {".pdf"})
    fields["photo"] = media_url(root, dest, value(profile, "photo"),
                                {".png", ".jpg", ".jpeg", ".webp"}, embed=True)
    paragraphs = re.split(r"\r?\n\s*\r?\n", field(profile, "bio", True))
    school = fields["school"]
    paragraphs[0] = paragraphs[0].replace(school, link(fields["school_url"], school), 1)
    # Keep the invitation editable as plain text in Pages CMS.
    audience = "prospective graduate students"
    paragraphs[-1] = paragraphs[-1].replace(
        audience, f'<strong style="color:var(--link)">{audience}</strong>', 1
    )
    fields["bio"] = "\n        ".join(f"<p>{p}</p>" for p in paragraphs if p.strip())
    for key in ("scholar", "orcid", "linkedin"):
        href = value(profile, key)
        snippet = Template((DESIGN / f"{key}.html").read_text(encoding="utf-8"))
        fields[key + "_link"] = snippet.substitute({key: url(href)}) if href else ""
    return fields


def byline(paper):
    published = paper["stage"] == "published"
    names = []
    for author in paper.get("authors") or []:
        name = field(author, "name", True)
        if published and author.get("corresponding") is True:
            name += STAR
        names.append(name)
    if not names:
        if published:
            raise ValueError("Add the author list for " + paper["title"])
        return ""
    if len(names) > 2:
        line = ", ".join(names[:-1]) + ", and " + names[-1]
    else:
        line = " and ".join(names)
    return f'<p class="byline">{"" if published else "With "}{line}</p>'


def doi_url(raw):
    if not raw:
        return ""
    doi = re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", raw, flags=re.I)
    if not re.fullmatch(r"10\.\d{4,9}/\S+", doi):
        raise ValueError(f"Check DOI {raw!r}. Enter a DOI beginning with 10. or its doi.org URL.")
    return escape("https://doi.org/" + quote(doi, safe="/:().-_~%+;=&,"))


def article(paper, number):
    title = field(paper, "title", True)
    published = paper["stage"] == "published"
    doi = doi_url(value(paper, "doi")) if published else ""
    heading = link(doi, title) if doi else title
    parts = [f"<h3>{heading}</h3>", byline(paper)]
    journal = field(paper, "journal")
    journal = f"<i>{journal}</i>" if journal else ""
    if published:
        volume = field(paper, "volume")
        issue = field(paper, "issue")
        if issue:
            volume += f"({issue})"
        citation = ", ".join(filter(None, [journal, volume, field(paper, "pages"), field(paper, "year")]))
        if citation:
            parts.append(f'<p class="journal">{citation}</p>')
    else:
        status = " ".join(filter(None, [field(paper, "status"), journal]))
        if status:
            parts.append(f'<p class="status">{status}</p>')
    summary = field(paper, "summary")
    actions = [link(doi, doi, ' class="doi"')] if doi else []
    if summary:
        actions.append(f'<button type="button" class="fold" aria-expanded="false" '
                       f'aria-controls="summary-{number}" aria-label="Summary of {title}">'
                       f'<span>Summary</span>{ARROW}</button>')
    if actions:
        parts.append('<div class="links">' + "\n            ".join(actions) + "</div>")
    if summary:
        parts.append(f'<p class="synopsis" id="summary-{number}" hidden>{summary}</p>')
    return '<article class="paper">\n          ' + "\n          ".join(filter(None, parts)) + "\n        </article>"


def section(key, title, body):
    if not body:
        return ""
    return (f'<section id="{key}" aria-labelledby="{key}-heading">\n'
            f'        <h2 id="{key}-heading">{title}</h2>\n        {body}\n      </section>')


def entries(items, tag="strong"):
    if not items:
        return ""
    rows = []
    for item in items:
        detail, when = field(item, "detail"), field(item, "date")
        desc = f"<p>{detail}</p>" if detail else ""
        dates = f'<span class="date">{when}</span>' if when else ""
        rows.append(f'<div class="entry"><div><{tag}>{field(item, "title", True)}</{tag}>'
                    f'{desc}</div>{dates}</div>')
    return '<div class="list">\n          ' + "\n          ".join(rows) + "\n        </div>"


def render(root, dest, site_url):
    def read(key):
        return json.loads((root / "content" / f"{key}.json").read_text(encoding="utf-8"))

    fields = profile_fields(read("profile"), root, dest)
    fields["canonical"] = ""
    if site_url:
        address = url(site_url.rstrip("/") + "/")
        fields["canonical"] = (f'<link rel="canonical" href="{address}">\n'
                               f'  <meta property="og:url" content="{address}">')
    fields["copyright_year"] = date.today().year
    groups = {"published": [], "working": []}
    for i, paper in enumerate(read("papers")["papers"], 1):
        groups[paper["stage"]].append(article(paper, i))
    fields["published"] = "\n\n        ".join(groups["published"])
    fields["author_key"] = KEY if STAR in fields["published"] else ""
    fields["working"] = section("working", "Working Papers", "\n\n        ".join(groups["working"]))
    fields["teaching"] = section("teaching", "Teaching", entries(read("teaching").get("courses")))
    awards = read("awards")
    body = entries(awards.get("awards"))
    if awards.get("grants"):
        body += '\n        <h3 class="subhead">Research Grants</h3>\n        ' + entries(awards["grants"])
    fields["awards"] = section("awards", "Selected Awards and Grants", body)
    work = read("industry")
    body = entries(work.get("jobs"), "h3")
    if field(work, "notes"):
        body += f'\n        <p class="note">{field(work, "notes")}</p>'
    fields["industry"] = section("industry", "Industry Experience", body)
    fields["section_links"] = "\n          ".join(
        f'<li><a href="#{k}">{k.title()}</a></li>'
        for k in ("teaching", "awards", "industry") if fields[k])
    markup = Template((DESIGN / "layout.html").read_text(encoding="utf-8")).substitute(fields)
    if not fields["published"]:
        markup = markup.replace('id="pub-heading">Publications', 'id="pub-heading">Papers')
    return markup


def build(root=ROOT, site_url=""):
    output = root / "dist"
    with TemporaryDirectory(dir=root) as temp:
        dest = Path(temp)
        shutil.copytree(DESIGN / "assets", dest / "assets")
        for name in ("style.css", "site.js"):
            shutil.copyfile(DESIGN / name, dest / name)
        page = render(root, dest, site_url)
        (dest / "index.html").write_text(page, encoding="utf-8")
        if output.exists():
            shutil.rmtree(output)
        dest.rename(output)
    return output / "index.html"


if __name__ == "__main__":
    print("Built", build(site_url=os.environ.get("SITE_URL", "")))
