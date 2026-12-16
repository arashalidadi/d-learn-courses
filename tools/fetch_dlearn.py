#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Download the session files (everything except videos) of a d-learn.ir course
into one folder per section and one sub-folder per session.

Run it on your own computer (the site must be reachable from your network):

    pip install requests beautifulsoup4
    python tools/fetch_dlearn.py                      # whole course
    python tools/fetch_dlearn.py --only "آمار"         # only sections whose title contains this text

The e-mail and password are asked at run time (or read from the environment
variables DLEARN_USER / DLEARN_PASS). They are never written to disk.

If the normal login does not work (captcha, SMS code, ...), log in with your
browser, copy the value of the "Cookie" request header from the developer
tools (Network tab) and run:

    python tools/fetch_dlearn.py --cookie "wordpress_logged_in_...=...; other=..."
"""
import argparse
import getpass
import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.parse import urljoin, urlparse, unquote

try:
    import requests
    from bs4 import BeautifulSoup
except ImportError:
    sys.exit("First run:  pip install requests beautifulsoup4")

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")
VIDEO_EXT = {".mp4", ".mkv", ".webm", ".mov", ".avi", ".m3u8", ".ts", ".m4v", ".flv", ".wmv", ".mp3", ".m4a"}
FILE_EXT = {".pdf", ".ipynb", ".py", ".zip", ".rar", ".7z", ".gz", ".tar", ".csv", ".tsv", ".xlsx", ".xls",
            ".pptx", ".ppt", ".docx", ".doc", ".txt", ".md", ".json", ".parquet", ".db", ".sqlite", ".sql",
            ".r", ".rmd", ".yml", ".yaml", ".pkl", ".feather", ".xml", ".html", ".htm"}
ASSET_HINTS = ("/wp-content/themes/", "/wp-content/plugins/", "/wp-includes/", "/wp-json/", "/feed/")
CONTENT_SELECTORS = [
    "#tutor-course-spotlight-overview", ".tutor-lesson-content-area", ".tutor-lesson-wrapper",
    ".tutor-course-topic-single-body", "#tutor-single-entry-content", ".tutor-course-spotlight-wrapper",
    "main", "article", "body",
]
ATTACH_CLASS = re.compile(r"attach|exercise|download|file", re.I)


def clean_name(text, limit=60):
    text = re.sub(r"[\u200c\u200e\u200f]", " ", text or "")
    text = re.sub(r'[\\/:*?"<>|\r\n\t]+', " ", text)
    text = re.sub(r"\s+", " ", text).strip(" .")
    return (text[:limit].strip(" .")) or "untitled"


def soup_of(html):
    return BeautifulSoup(html, "html.parser")


def is_logged_in(session):
    return any(c.name.startswith("wordpress_logged_in") for c in session.cookies)


def login(session, base, user, password, debug_dir):
    """Try the Tutor LMS login first, then the plain WordPress login."""
    try:
        r = session.get(urljoin(base, "/dashboard/"), timeout=40)
        html = r.text
    except requests.RequestException as e:
        sys.exit(f"The site is not reachable from this computer: {e}")
    nonce = None
    m = re.search(r'name="_tutor_nonce"\s+value="([^"]+)"', html) or re.search(r'"_tutor_nonce"\s*:\s*"([^"]+)"', html)
    if m:
        nonce = m.group(1)
    data = {"action": "tutor_user_login", "tutor_action": "tutor_user_login", "log": user, "pwd": password,
            "rememberme": "forever", "redirect_to": urljoin(base, "/dashboard/")}
    if nonce:
        data["_tutor_nonce"] = nonce
    try:
        session.post(urljoin(base, "/wp-admin/admin-ajax.php"), data=data, timeout=40,
                     headers={"X-Requested-With": "XMLHttpRequest", "Referer": r.url})
    except requests.RequestException:
        pass
    if is_logged_in(session):
        return "tutor"
    try:
        session.post(r.url, data=data, timeout=40, headers={"Referer": r.url})
    except requests.RequestException:
        pass
    if is_logged_in(session):
        return "tutor-form"
    session.cookies.set("wordpress_test_cookie", "WP Cookie check", domain=urlparse(base).hostname)
    try:
        r2 = session.post(urljoin(base, "/wp-login.php"), timeout=40, headers={"Referer": urljoin(base, "/wp-login.php")},
                          data={"log": user, "pwd": password, "wp-submit": "Log In", "rememberme": "forever",
                                "redirect_to": urljoin(base, "/dashboard/"), "testcookie": "1"})
        if debug_dir:
            (debug_dir / "login_response.html").write_text(r2.text, encoding="utf-8")
    except requests.RequestException:
        pass
    return "wp-login" if is_logged_in(session) else None


def parse_curriculum(html, base):
    """Return [(section_title, [ {title, url, duration} ])] in page order."""
    soup = soup_of(html)
    sections, index = [], {}
    seen = set()
    for a in soup.find_all("a", href=True):
        href = urljoin(base, a["href"])
        if not re.search(r"/(lesson|lessons|assignments|assignment)/", urlparse(href).path):
            continue
        key = urlparse(href).path.rstrip("/").split("/")[-1]
        if key in seen:
            continue
        title = clean_name(a.get_text(" ", strip=True), 120)
        if not title:
            continue
        seen.add(key)
        sec = None
        for parent in a.parents:
            cls = " ".join(parent.get("class") or [])
            if "tutor-accordion-item" in cls.split() or "tutor-course-topic" in cls:
                head = parent.find(class_=re.compile(r"accordion-item-header|topic-title|course-topic-title"))
                if head:
                    sec = head.get_text(" ", strip=True)
                break
        if not sec:
            h = a.find_previous(["h4", "h3"])
            sec = h.get_text(" ", strip=True) if h else "بدون سرفصل"
        sec = clean_name(re.sub(r"\s+", " ", sec), 80)
        item = a.find_parent(class_=re.compile(r"content-list-item|course-lesson")) or a.find_parent("li") or a.parent
        dur = ""
        if item:
            m = re.search(r"\b(\d{1,2}:\d{2}(?::\d{2})?)\b", item.get_text(" ", strip=True))
            dur = m.group(1) if m else ""
        if sec not in index:
            index[sec] = len(sections)
            sections.append((sec, []))
        sections[index[sec]][1].append({"title": title, "url": href, "duration": dur, "slug": unquote(key)})
    return sections


def find_content(soup):
    for sel in CONTENT_SELECTORS:
        node = soup.select_one(sel)
        if node and len(node.get_text(strip=True)) > 20:
            return node
    return soup


def collect_links(soup, page_url, host):
    """Return (files, external_links). files = list of (url, suggested_name)."""
    files, external, seen = [], [], set()
    content = find_content(soup)
    for a in soup.find_all("a", href=True):
        href = urljoin(page_url, a["href"].strip())
        p = urlparse(href)
        if p.scheme not in ("http", "https") or href in seen:
            continue
        ext = os.path.splitext(unquote(p.path))[1].lower()
        if ext in VIDEO_EXT or any(h in p.path for h in ASSET_HINTS):
            continue
        in_attach = any(ATTACH_CLASS.search(" ".join(par.get("class") or [])) for par in [a, *list(a.parents)[:5]])
        same_host = p.hostname and p.hostname.endswith(host)
        text = a.get_text(" ", strip=True)
        if same_host:
            is_upload = "/wp-content/uploads/" in p.path
            if (ext in FILE_EXT and ext not in (".html", ".htm") and (is_upload or in_attach or a.has_attr("download"))) \
                    or (a.has_attr("download")) or (is_upload and ext and ext not in (".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg")):
                seen.add(href)
                name = a.get("download") or os.path.basename(unquote(p.path)) or text
                files.append((href, clean_name(name, 120)))
        else:
            if a in content.find_all("a") or in_attach:
                seen.add(href)
                external.append((text or href, href))
    return files, external


def download(session, url, dest, referer, max_mb):
    try:
        with session.get(url, stream=True, timeout=120, headers={"Referer": referer}) as r:
            if r.status_code != 200:
                return f"HTTP {r.status_code}"
            ctype = r.headers.get("Content-Type", "")
            if ctype.startswith("video/") or ctype.startswith("audio/"):
                return "skipped (video)"
            size = int(r.headers.get("Content-Length") or 0)
            if max_mb and size > max_mb * 1024 * 1024:
                return f"skipped (bigger than {max_mb} MB: {size / 1e6:.0f} MB)"
            cd = r.headers.get("Content-Disposition", "")
            m = re.search(r"filename\*?=(?:UTF-8'')?\"?([^\";]+)", cd)
            if m and not os.path.splitext(dest.name)[1]:
                dest = dest.with_name(clean_name(unquote(m.group(1)), 120))
            if os.path.splitext(dest.name)[1].lower() in VIDEO_EXT:
                return "skipped (video)"
            if dest.exists() and size and dest.stat().st_size == size:
                return f"ok (already there) -> {dest.name}"
            tmp = dest.with_name(dest.name + ".part")
            done = 0
            with open(tmp, "wb") as f:
                for chunk in r.iter_content(1 << 16):
                    f.write(chunk)
                    done += len(chunk)
                    if max_mb and done > max_mb * 1024 * 1024:
                        f.close()
                        tmp.unlink(missing_ok=True)
                        return f"skipped (bigger than {max_mb} MB)"
            tmp.replace(dest)
            return f"ok ({done / 1e6:.2f} MB) -> {dest.name}"
    except requests.RequestException as e:
        return f"error: {e}"


def html_to_text(node):
    for bad in node.find_all(["script", "style", "noscript", "svg", "iframe", "video", "form", "nav"]):
        bad.decompose()
    lines = [re.sub(r"\s+", " ", t).strip() for t in node.get_text("\n").split("\n")]
    out, prev = [], None
    for t in lines:
        if t and t != prev:
            out.append(t)
        prev = t
    return "\n\n".join(out)


def main():
    ap = argparse.ArgumentParser(description="Download non-video session files of a d-learn.ir course.")
    ap.add_argument("--course", default="https://d-learn.ir/courses/pyda/", help="course page URL")
    ap.add_argument("--out", default="course-files", help="output folder (default: course-files)")
    ap.add_argument("--only", default="", help="only sections whose title contains this text")
    ap.add_argument("--cookie", default="", help="Cookie header copied from the browser (skips the login)")
    ap.add_argument("--max-mb", type=int, default=45, help="skip single files bigger than this (default 45 MB)")
    ap.add_argument("--delay", type=float, default=1.0, help="pause between pages, seconds")
    args = ap.parse_args()

    base = "{0.scheme}://{0.netloc}".format(urlparse(args.course))
    host = urlparse(args.course).hostname
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    debug_dir = Path("_debug")
    debug_dir.mkdir(exist_ok=True)

    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept-Language": "fa-IR,fa;q=0.9,en;q=0.8"})

    if args.cookie:
        for part in args.cookie.split(";"):
            if "=" in part:
                k, v = part.strip().split("=", 1)
                s.cookies.set(k, v, domain=host)
        print("Using the browser cookie.")
    else:
        user = os.environ.get("DLEARN_USER") or input("d-learn e-mail: ").strip()
        password = os.environ.get("DLEARN_PASS") or getpass.getpass("d-learn password (hidden): ")
        how = login(s, base, user, password, debug_dir)
        if not how:
            sys.exit("Login failed. Log in with your browser and use --cookie (see the top of this file).")
        print(f"Logged in ({how}).")

    r = s.get(args.course, timeout=60)
    (debug_dir / "course.html").write_text(r.text, encoding="utf-8")
    sections = parse_curriculum(r.text, base)
    n_lessons = sum(len(ls) for _, ls in sections)
    print(f"Found {len(sections)} sections and {n_lessons} sessions.")
    if n_lessons == 0:
        sys.exit("No session links were found on the course page. Please send me the file _debug/course.html")

    manifest = {"course": args.course, "fetched": time.strftime("%Y-%m-%d %H:%M"), "sections": []}
    total_files = 0
    for si, (sec, lessons) in enumerate(sections, 1):
        if args.only and args.only not in sec:
            continue
        sec_dir = out / f"{si:02d} - {clean_name(sec, 50)}"
        sec_entry = {"index": si, "title": sec, "folder": sec_dir.name, "lessons": []}
        print(f"\n== {si:02d}. {sec}")
        for li, les in enumerate(lessons, 1):
            les_dir = sec_dir / f"{li:02d} - {clean_name(les['title'], 50)}"
            les_dir.mkdir(parents=True, exist_ok=True)
            url = les["url"]
            page = None
            for candidate in (url, url.replace("/courses/undefined/", urlparse(args.course).path.rstrip("/") + "/")):
                try:
                    resp = s.get(candidate, timeout=60)
                except requests.RequestException as e:
                    print(f"   {li:02d}. {les['title']}: error {e}")
                    continue
                if resp.status_code == 200 and re.search(r"/(lesson|lessons|assignments|assignment)/", urlparse(resp.url).path):
                    page, url = resp, candidate
                    break
            entry = {"index": li, "title": les["title"], "duration": les["duration"], "url": url,
                     "folder": les_dir.name, "files": [], "links": []}
            if page is None:
                print(f"   {li:02d}. {les['title']}: page not accessible")
                entry["error"] = "page not accessible"
                sec_entry["lessons"].append(entry)
                continue
            (debug_dir / f"{si:02d}_{li:02d}.html").write_text(page.text, encoding="utf-8")
            soup = soup_of(page.text)
            files, external = collect_links(soup, page.url, host)
            results = []
            for furl, name in files:
                if not os.path.splitext(name)[1]:
                    name = clean_name(os.path.basename(unquote(urlparse(furl).path)) or name, 120)
                status = download(s, furl, les_dir / name, page.url, args.max_mb)
                results.append((name, furl, status))
                if status.startswith("ok"):
                    total_files += 1
                    name = status.split("-> ")[-1]
                entry["files"].append({"name": name, "url": furl, "status": status})
            entry["links"] = [{"text": t, "url": u} for t, u in external]
            text = html_to_text(find_content(soup_of(page.text)))
            md = [f"# {les['title']}", "", f"- سرفصل: {sec}", f"- مدت ویدیو: {les['duration'] or '—'}", f"- صفحهٔ جلسه: {url}", ""]
            md += ["## فایل‌های جلسه", ""] + ([f"- `{n}` — {st}" for n, _, st in results] or ["- (فایلی پیدا نشد)"]) + [""]
            if external:
                md += ["## پیوندهای بیرونی", ""] + [f"- [{t}]({u})" for t, u in external] + [""]
            md += ["## متن صفحهٔ جلسه", "", text, ""]
            (les_dir / "README.md").write_text("\n".join(md), encoding="utf-8")
            print(f"   {li:02d}. {les['title']}: {sum(1 for x in results if x[2].startswith('ok'))} file(s), {len(external)} link(s)")
            for n, _, st in results:
                if not st.startswith("ok"):
                    print(f"        ! {n}: {st}")
            sec_entry["lessons"].append(entry)
            time.sleep(args.delay)
        manifest["sections"].append(sec_entry)

    mpath = out / "manifest.json"
    if mpath.exists() and args.only:
        try:
            old = json.loads(mpath.read_text(encoding="utf-8"))
            keep = [x for x in old.get("sections", []) if x["index"] not in {y["index"] for y in manifest["sections"]}]
            manifest["sections"] = sorted(keep + manifest["sections"], key=lambda x: x["index"])
        except Exception:
            pass
    mpath.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nDone. {total_files} file(s) saved under '{out}'. The list is in {mpath}.")
    print("Raw pages are in _debug/ (not uploaded). If a session shows 0 files but has files on the site, send me its _debug page.")


if __name__ == "__main__":
    main()
