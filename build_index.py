#!/usr/bin/env python3
"""Builds the Package Center index (site/index.json) from the latest stable release of each project in projects.json.

For each project: the latest release that is not a pre-release (GitHub's "latest"), its .spk asset, downloaded to read
the package's own INFO (name, version, names, description, dependencies...) and icons, and to compute md5 and size.
The changelog is the release notes as plain text (Package Center shows text only: no Markdown, no HTML).
Needs only read access to public repositories; GITHUB_TOKEN raises the API rate limit when set.
"""
import hashlib, io, json, os, re, sys, tarfile, urllib.request

API = "https://api.github.com"
PAGES = os.environ.get("PAGES_URL", "https://run51.github.io/synology-packages").rstrip("/")
OUT = sys.argv[1] if len(sys.argv) > 1 else "site"
MAX_CHANGELOG = 900
MAX_POINTS = 6


def get(url, accept="application/vnd.github+json"):
    req = urllib.request.Request(url, headers={"User-Agent": "synology-packages-index", "Accept": accept})
    token = os.environ.get("GITHUB_TOKEN")
    if token and url.startswith(API):
        req.add_header("Authorization", "Bearer " + token)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def read_info(text):
    info = {}
    for line in text.splitlines():
        m = re.match(r'^\s*([A-Za-z0-9_]+)\s*=\s*"?(.*?)"?\s*$', line)
        if m:
            info[m.group(1)] = m.group(2)
    return info


def plain(s):
    s = re.sub(r"!\[[^\]]*\]\([^)]+\)", "", s)
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
    s = re.sub(r"<[^>]+>", "", s)
    s = re.sub(r"(\*\*|__|`)", "", s)
    s = re.sub(r"(?<![\w*])\*([^*]+)\*(?!\w)", r"\1", s)
    return s.strip()


def changelog(body, url):
    """Release notes as a short Package Center summary. Package Center shows the changelog as one block of text: it
    strips HTML tags (<br> and <br/> included) and ignores newlines, for SynoCommunity's packages too. So, as they do:
    the opening sentence, then short numbered points ("1. Qobuz search: artists before tracks."), each bullet reduced
    to its bold lead (else its first sentence), no section headings, no version line, at most MAX_POINTS points,
    and the link to the full notes. Suggested by AceOfSnakes (emby-oppo-remote issue #5)."""
    blocks, cur = [], None
    for line in (body or "").splitlines():
        s = line.strip()
        if not s or s.startswith("<img ") or s.startswith("**Install:**") or set(s) <= set("-*_ "):
            cur = None
            continue
        if s.startswith("#"):
            blocks.append(["#" + s.lstrip("#").strip()])
            cur = None
        elif s.startswith(("- ", "* ")):
            cur = ["• " + s[2:]]
            blocks.append(cur)
        elif cur is None:
            cur = [s]
            blocks.append(cur)
        else:
            cur.append(s)
    def first_sentence(t, limit=110):
        m = re.match(r"(.+?[.!?])(\s|$)", t)
        t = m.group(1) if m else t
        return t if len(t) <= limit else t[:limit].rsplit(" ", 1)[0].rstrip(" ,;:(") + "…"
    intro, points = "", []
    for b in blocks:
        text = " ".join(b)
        if text.startswith("#"):
            continue  # section headings would break the numbering
        if text.startswith("• "):
            lead = re.match(r"•\s+\*\*(.+?)\*\*", text)
            if lead:
                point = plain(lead.group(1))
            else:
                if "unchanged" in text:
                    continue  # the closing "X 1.2, Y 0.5 (unchanged)" line
                point = first_sentence(plain(text[2:]))
            point = point.rstrip(" .:;,")
            if point:
                points.append(point)
        elif not intro:
            intro = first_sentence(plain(text), 160)
    out, n = intro, 0
    for point in points[:MAX_POINTS]:
        item = "%d. %s%s" % (n + 1, point, "" if point.endswith("…") else ".")
        if len(out) + len(item) + 1 > MAX_CHANGELOG:
            break
        out += (" " if out else "") + item
        n += 1
    if n < len(points):
        out += " (and %d more)" % (len(points) - n)
    return out + " Full release notes: " + url


def downloads(repo):
    """Total downloads of the package (.spk assets of every release, pre-releases included), shown by Package Center as
    download_count. Suggested by AceOfSnakes (emby-oppo-remote issue #7)."""
    total, page = 0, 1
    while True:
        releases = json.loads(get(f"{API}/repos/{repo}/releases?per_page=100&page={page}"))
        for r in releases:
            total += sum(a.get("download_count", 0) for a in r.get("assets", []) if a["name"].lower().endswith(".spk"))
        if len(releases) < 100:
            return total
        page += 1


def entry(project):
    repo = project["repo"]
    release = json.loads(get(f"{API}/repos/{repo}/releases/latest"))
    spks = [a for a in release.get("assets", []) if a["name"].lower().endswith(".spk")]
    if not spks:
        raise RuntimeError(f"{repo} {release['tag_name']}: no .spk in the latest release")
    asset = spks[0]
    data = get(asset["browser_download_url"], accept="application/octet-stream")
    with tarfile.open(fileobj=io.BytesIO(data)) as spk:
        info = read_info(spk.extractfile("INFO").read().decode("utf-8"))
        package = info["package"]
        thumbs = []
        for member, size in (("PACKAGE_ICON.PNG", 72), ("PACKAGE_ICON_256.PNG", 256)):
            try:
                icon = spk.extractfile(member).read()
            except KeyError:
                continue
            os.makedirs(os.path.join(OUT, "icons"), exist_ok=True)
            name = f"icons/{package}_{size}.png"
            with open(os.path.join(OUT, name), "wb") as f:
                f.write(icon)
            thumbs.append(f"{PAGES}/{name}")
    e = {
        "package": package,
        "version": info["version"],
        "dname": info.get("displayname", package),
        "desc": info.get("description", ""),
        "link": asset["browser_download_url"],
        "md5": hashlib.md5(data).hexdigest(),
        "size": len(data),
        "maintainer": info.get("maintainer", ""),
        "changelog": changelog(release.get("body"), release["html_url"]),
        "thumbnail": thumbs,
        "deppkgs": info.get("install_dep_packages") or None,
        "conflictpkgs": info.get("install_conflict_packages") or None,
        "silent_upgrade": info.get("silent_upgrade") == "yes",
        "beta": False,
        "download_count": downloads(repo),
    }
    for key in ("maintainer_url", "distributor", "distributor_url"):
        if info.get(key):
            e[key] = info[key]
    e.update(project.get("overrides", {}))
    print(f"{repo}: {package} {e['version']} ({asset['name']}, {e['size']} bytes, {e['download_count']} downloads)", file=sys.stderr)
    return e


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "projects.json"), encoding="utf-8") as f:
        projects = json.load(f)
    os.makedirs(OUT, exist_ok=True)
    packages = [entry(p) for p in projects]
    with open(os.path.join(OUT, "index.json"), "w", encoding="utf-8") as f:
        json.dump({"packages": packages}, f, indent=2, ensure_ascii=False)
        f.write("\n")


if __name__ == "__main__":
    main()
