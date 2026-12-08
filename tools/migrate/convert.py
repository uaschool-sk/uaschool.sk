"""One-time conversion of the WordPress site into Hugo content.

Usage (from the repository root):
    python3 -I tools/migrate/wpress.py uaschool-*.wpress export \
        database.sql uploads/ themes/education-base/
    python3 -I tools/migrate/convert.py WordPress.2026-12-08.xml export DRAFTS_DIR

Writes content/, static/wp-content/ (the one PDF), assets/images/ and
docs/url-map.md. Unpublished posts go to DRAFTS_DIR, outside the repository.
Photos are scaled to 2560 px and lose their EXIF data on the way in.
"""

import os
import re
import shutil
import sys
import xml.etree.ElementTree as ET
from urllib.parse import unquote, urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gutenberg  # noqa: E402
import media  # noqa: E402
import sqldump  # noqa: E402

NS = {
    "wp": "http://wordpress.org/export/1.2/",
    "content": "http://purl.org/rss/1.0/modules/content/",
    "excerpt": "http://wordpress.org/export/1.2/excerpt/",
}

# WordPress id -> (content path, slug). The slug is the last URL segment.
# Slugs for posts and the Cyrillic or demo pages were picked by hand.
PAGES = {
    # news posts: content/news/<slug>/index.md, URL /YYYY/MM/DD/<slug>/
    328: ("news", "vypusknyi-2022"),
    340: ("news", "art-therapy"),
    362: ("news", "festyval-svit-v-odnomu-mistsi"),
    366: ("news", "rodynnyi-kvest-kliuch-vid-ukrainy"),
    374: ("news", "osvita-pid-chas-viiny"),
    383: ("news", "vsesvitnii-den-bizhentsiv-2023"),
    401: ("news", "rizdviane-sviato-2023"),
    410: ("news", "vystavka-nevydani-dyplomy"),
    448: ("news", "laska-kvitne-v-kazdom-veku"),
    # projects
    423: ("projects", "urban-club"),
    167: ("projects", "preschoolers"),
    141: ("projects", "school-library"),
    143: ("projects", "classrooms"),
    139: ("projects", "ukrainian-school-in-evacuation"),
    # team
    147: ("team", "mariia-rybak"),
    153: ("team", "mariia-tkachenko"),
    161: ("team", "olha-ostrohliad"),
    151: ("team", "natalia-savchuk"),
    149: ("team", "tetiana-petiurenko"),
    # testimonials
    157: ("testimonials", "yurii-neliepa"),
    159: ("testimonials", "yuliia-bazaka"),
    395: ("testimonials", "mariana-novikova"),
    393: ("testimonials", "olena-marianova"),
    # top-level pages
    117: ("", "gallery"),
    165: ("", "message-from-director"),
}

# Order on the section list pages, matching the order on the old home page.
WEIGHTS = {423: 1, 167: 2, 141: 3, 143: 4, 139: 5,
           153: 1, 161: 2, 151: 3, 149: 4, 147: 5,
           157: 1, 159: 2, 395: 3, 393: 4}

# Pages whose body is theme demo text (Lorem Ipsum). The body is dropped.
DEMO_BODY = {147, 163, 129}

SECTIONS = {145: "projects", 155: "team", 163: "testimonials", 129: "news"}

TAG_SLUGS = {"%d0%b2%d0%b8%d1%81%d1%82%d0%b0%d0%b2%d0%ba%d0%b0": "vystavka"}

# Placed by hand: the contact page, whose body was a Contact Form 7 form.
HANDWRITTEN = {127: ("contact", "/contact/")}


def yaml_str(s):
    s = str(s)
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def front_matter(fm):
    lines = ["---"]
    for k, v in fm.items():
        if v is None or v == [] or v == "":
            continue
        if isinstance(v, bool):
            lines.append(f"{k}: {'true' if v else 'false'}")
        elif isinstance(v, int):
            lines.append(f"{k}: {v}")
        elif isinstance(v, list) and v and isinstance(v[0], dict):
            lines.append(f"{k}:")
            for item in v:
                first = True
                for ik, iv in item.items():
                    if iv in (None, ""):
                        continue
                    lines.append(f"  {'- ' if first else '  '}{ik}: {yaml_str(iv)}")
                    first = False
        elif isinstance(v, list):
            lines.append(f"{k}:")
            lines += [f"  - {yaml_str(x)}" for x in v]
        else:
            lines.append(f"{k}: {yaml_str(v)}")
    lines.append("---")
    return "\n".join(lines) + "\n"


class Site:
    def __init__(self, xml_path, export_dir, root):
        self.export, self.root = export_dir, root
        tree = ET.parse(xml_path)
        self.items = {}
        self.attachments = {}
        for it in tree.getroot().iter("item"):
            pid = int(it.findtext("wp:post_id", namespaces=NS))
            rec = {
                "id": pid,
                "type": it.findtext("wp:post_type", namespaces=NS),
                "status": it.findtext("wp:status", namespaces=NS),
                "title": it.findtext("title") or "",
                "link": it.findtext("link"),
                "date": it.findtext("wp:post_date", namespaces=NS),
                "name": it.findtext("wp:post_name", namespaces=NS),
                "parent": int(it.findtext("wp:post_parent", namespaces=NS)),
                "content": it.findtext("content:encoded", namespaces=NS) or "",
                "excerpt": it.findtext("excerpt:encoded", namespaces=NS) or "",
                "url": it.findtext("wp:attachment_url", namespaces=NS),
                "terms": [(c.get("domain"), c.get("nicename"))
                          for c in it.findall("category")],
                "meta": {m.findtext("wp:meta_key", namespaces=NS):
                         m.findtext("wp:meta_value", namespaces=NS)
                         for m in it.findall("wp:postmeta", NS)},
            }
            if rec["type"] == "attachment":
                self.attachments[pid] = rec
            else:
                self.items[pid] = rec
        self.urlmap = []  # (old path, new path, note)

    # --- URLs -----------------------------------------------------------

    def new_url(self, pid):
        if pid == 131:
            return "/"
        if pid in SECTIONS:
            return "/blog/" if pid == 129 else f"/{SECTIONS[pid]}/"
        if pid in HANDWRITTEN:
            return HANDWRITTEN[pid][1]
        section, slug = PAGES[pid]
        if section == "news":
            y, m, d = self.items[pid]["date"][:10].split("-")
            return f"/{y}/{m}/{d}/{slug}/"
        return f"/{section}/{slug}/" if section else f"/{slug}/"

    def old_path(self, pid):
        return urlparse(self.items[pid]["link"]).path

    def aliases(self, pid):
        old = unquote(self.old_path(pid))
        new = self.new_url(pid)
        out = []
        if old != new:
            out.append(old)
        rec = self.items[pid]
        oldslug = rec["meta"].get("_wp_old_slug")
        if oldslug and rec["type"] == "post":
            y, m, d = rec["date"][:10].split("-")
            out.append(f"/{y}/{m}/{d}/{unquote(oldslug)}/")
        return out

    def link(self, url):
        u = urlparse(url)
        if u.netloc in ("uaschool.sk", "www.uaschool.sk"):
            for pid in list(PAGES) + list(SECTIONS) + list(HANDWRITTEN):
                if pid in self.items and self.old_path(pid) == u.path:
                    return self.new_url(pid)
            return u.path
        return url

    # --- Media ----------------------------------------------------------

    def source_file(self, url):
        rel = unquote(urlparse(url).path).split("/wp-content/uploads/", 1)[1]
        path = os.path.join(self.export, "uploads", rel)
        unscaled = path.replace("-scaled.", ".")
        if unscaled != path and os.path.exists(unscaled):
            return unscaled
        return path

    @staticmethod
    def bundle_name(url):
        base = os.path.basename(unquote(urlparse(url).path)).lower()
        base = re.sub(r"-scaled(?=\.)", "", base)
        base = re.sub(r"-e\d{10,}(?=\.)", "", base)
        base = re.sub(r"[^a-z0-9.]+", "-", base).strip("-")
        base = base.replace(".jpeg", ".jpg")
        if not re.fullmatch(r"[a-z0-9][a-z0-9.-]*\.(jpg|png)", base):
            raise ValueError(f"cannot name {url}")
        return base

    def copy_image(self, att_id, url, bundle_dir):
        if att_id is not None and att_id in self.attachments:
            url = self.attachments[att_id]["url"]
        name = self.bundle_name(url)
        dest = os.path.join(bundle_dir, name)
        if not os.path.exists(dest):
            media.import_image(self.source_file(url), dest)
        return name

    def att_alt(self, att_id):
        a = self.attachments.get(att_id)
        if not a:
            return ""
        return (a["meta"].get("_wp_attachment_image_alt") or "").strip()

    # --- Writing --------------------------------------------------------

    def bundle_dir(self, pid):
        section, slug = PAGES[pid]
        return os.path.join(self.root, "content", section, slug)

    def write(self, path, fm, body):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(front_matter(fm))
            if body.strip():
                f.write("\n" + body.strip() + "\n")

    def convert_item(self, pid, bundle_dir):
        rec = self.items[pid]
        gallery = []
        site = self

        class Ctx:
            def image(self, att_id, url):
                return site.copy_image(att_id, url, bundle_dir)

            def gallery(self, items):
                for name, alt, caption in items:
                    gallery.append({"image": name, "alt": alt, "caption": caption})
                return "{{< gallery >}}"

            def link(self, url):
                return site.link(url)

            def post_list(self, taxonomy, term_id):
                slug = {23: "ukrainian-school-in-evacuation"}[term_id]
                return '{{< post-list category="%s" >}}' % slug

            def file(self, att_id, href):
                path = unquote(urlparse(href).path)
                src = os.path.join(site.export, "uploads",
                                   path.split("/wp-content/uploads/", 1)[1])
                dest = os.path.join(site.root, "static", path.lstrip("/"))
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                shutil.copyfile(src, dest)
                return f"[Завантажити презентацію (PDF)]({path})"

        html = rec["content"]
        m = re.search(r'\[gallery [^\]]*ids="([\d,]+)"[^\]]*\]', html)
        if m:
            for att in [int(x) for x in m.group(1).split(",")]:
                name = self.copy_image(att, None, bundle_dir)
                gallery.append({"image": name, "alt": self.att_alt(att), "caption": ""})
            html = html.replace(m.group(), "GALLERYSHORTCODE")
        body = "" if pid in DEMO_BODY else gutenberg.convert(html, Ctx())
        body = body.replace("GALLERYSHORTCODE", "{{< gallery >}}")
        # The page template shows the gallery after the text by default, so the
        # shortcode is only kept where photos sit in the middle of the text.
        if body.rstrip().endswith("{{< gallery >}}"):
            body = body.rstrip()[:-len("{{< gallery >}}")].rstrip() + "\n"
        return body, gallery

    def common_fm(self, pid, bundle_dir):
        rec = self.items[pid]
        meta = rec["meta"]
        thumb = meta.get("_thumbnail_id")
        image = self.copy_image(int(thumb), None, bundle_dir) if thumb else None
        excerpt = gutenberg.inline(rec["excerpt"], self).replace("**", "")
        if pid == 165:
            excerpt = ""  # the excerpt repeats the body's opening paragraphs
        return {
            "title": rec["title"].strip(),
            "description": (meta.get("_yoast_wpseo_metadesc") or "").strip(),
            "summary": excerpt,
            "image": image,
            "imageAlt": self.att_alt(int(thumb)) if thumb else "",
        }

    def page(self, pid):
        section, slug = PAGES[pid]
        rec = self.items[pid]
        bdir = self.bundle_dir(pid)
        os.makedirs(bdir, exist_ok=True)
        fm = self.common_fm(pid, bdir)
        if section == "news":
            fm = {
                "title": fm["title"],
                "date": rec["date"].replace(" ", "T"),
                "slug": slug,
                "description": fm["description"],
                "summary": fm["summary"],
                "image": fm["image"],
                "imageAlt": fm["imageAlt"],
                "categories": [n for d, n in rec["terms"] if d == "category"],
                "tags": [TAG_SLUGS.get(n, n) for d, n in rec["terms"] if d == "post_tag"],
            }
        else:
            if pid in WEIGHTS:
                fm["weight"] = WEIGHTS[pid]
        body, gallery = self.convert_item(pid, bdir)
        fm["gallery"] = gallery
        fm["aliases"] = self.aliases(pid)
        self.write(os.path.join(bdir, "index.md"), fm, body)
        self.record(pid)

    def record(self, pid, note=""):
        self.urlmap.append((unquote(self.old_path(pid)), self.new_url(pid),
                            self.items[pid]["title"].strip(), note))

    def section_index(self, pid, section, title=None):
        rec = self.items[pid]
        fm = {"title": title or rec["title"].strip(), "aliases": self.aliases(pid)}
        self.write(os.path.join(self.root, "content", section, "_index.md"), fm, "")
        self.record(pid)

    def draft(self, pid, outdir):
        rec = self.items[pid]
        bdir = os.path.join(outdir, f"draft-{pid}")
        os.makedirs(bdir, exist_ok=True)
        body, gallery = self.convert_item(pid, bdir)
        fm = {"title": rec["title"], "date": rec["date"].replace(" ", "T"),
              "slug": "", "draft": True, "gallery": gallery,
              "categories": [n for d, n in rec["terms"] if d == "category"]}
        self.write(os.path.join(bdir, "index.md"), fm, body)
        return bdir


def home(site, sql_opts):
    """Content of the old home page: slider, director's word, widgets."""
    mods = sqldump.unserialize(sql_opts["theme_mods_education-base"])
    theme = mods["education_base_theme_options"]
    import json
    slides = [int(s["selectpage"]) for s in json.loads(theme["education-base-all-slides"])]
    w = lambda name: sqldump.unserialize(sql_opts["widget_education_base_" + name])  # noqa: E731
    order = lambda d: [int(v["page_id"]) for v in d["at_all_page_items"].values()]  # noqa: E731
    course, team, testi = w("course")[3], w("team")[3], w("testimonial")[3]
    path = lambda pid: site.new_url(pid).strip("/")  # noqa: E731

    home_dir = os.path.join(site.root, "content")
    bg = site.copy_image(None, testi["bg_image"], home_dir)
    fm = {
        "title": "Українська школа в Братиславі",
        "description": sql_opts["blogdescription"],
        "slides": [path(p) for p in slides],
        "welcome": path(w("fdcolumn")[3]["page_id"]),
        "projects": [path(p) for p in order(course)],
        "team": [path(p) for p in order(team)],
        "testimonials": [path(p) for p in order(testi)],
        "testimonialsBackground": bg,
        "newsCount": w("posts_col")[3]["post_number"],
    }
    site.write(os.path.join(home_dir, "_index.md"), fm, "")
    site.record(131)
    print("theme settings worth keeping:")
    for k in ("education-base-phone-number", "education-base-top-email",
              "education-base-facebook-url", "education-base-youtube-url",
              "education-base-footer-copyright", "education-base-primary-color",
              "education-base-header-top-color", "education-base-footer-color",
              "education-base-footer-bottom-color"):
        print(f"  {k} = {theme[k]}")


def taxonomies(site, root):
    cats = {"general": "Загальне",
            "ukrainian-school-in-evacuation": "Українська школа в евакуації",
            "early-learning-group": "Дошкільнятко"}
    tags = {"graduation": "випускний", "vystavka": "виставка", "education": "освіта",
            "holiday": "свято", "festival": "фестиваль", "photo": "фото"}
    for kind, terms, old in (("categories", cats, "category"), ("tags", tags, "tag")):
        site.write(os.path.join(root, "content", kind, "_index.md"),
                   {"title": "Рубрики" if kind == "categories" else "Мітки"}, "")
        for slug, title in terms.items():
            fm = {"title": title}
            olds = [k for k, v in TAG_SLUGS.items() if v == slug]
            if olds:
                fm["aliases"] = [f"/{old}/{unquote(olds[0])}/"]
                site.urlmap.append((f"/{old}/{unquote(olds[0])}/", f"/{old}/{slug}/",
                                    title, ""))
            site.write(os.path.join(root, "content", kind, slug, "_index.md"), fm, "")


def main(xml_path, export_dir, drafts_dir):
    root = os.getcwd()
    site = Site(xml_path, export_dir, root)
    with open(os.path.join(export_dir, "database.sql"), encoding="utf-8") as f:
        opts = sqldump.options(f.read())

    for pid in PAGES:
        site.page(pid)
    for pid, section in SECTIONS.items():
        title = "Новини" if section == "news" else None
        site.section_index(pid, section, title)
    site.record(127)
    home(site, opts)
    taxonomies(site, root)

    for pid, rec in site.items.items():
        if rec["type"] == "post" and rec["status"] != "publish":
            print("draft saved to", site.draft(pid, drafts_dir))

    favicon = site.attachments[int(opts["site_icon"])]["url"]
    media.import_image(site.source_file(favicon),
                       os.path.join(root, "assets", "images", "site-icon.png"))

    with open(os.path.join(root, "docs", "url-map.md"), "w", encoding="utf-8") as f:
        f.write("# Old and new addresses\n\n"
                "Generated by `tools/migrate/convert.py`. Each old address that "
                "changed now serves a redirect page to the new one.\n\n"
                "| Old address | New address | Page |\n|---|---|---|\n")
        for old, new, title, _ in sorted(site.urlmap, key=lambda r: r[1]):
            f.write(f"| `{old}` | `{new}` | {title} |\n")
        f.write("\nAlso kept:\n\n"
                "- `/2022/06/27/арт-терапія/`, the earlier address of the art therapy "
                "post, redirects to `/2022/06/27/art-therapy/`.\n"
                "- `/wp-content/uploads/2022/09/Освіта-під-час-війни.pdf` stays at "
                "its old address.\n"
                "- `/feed/` serves the RSS feed. `/index.xml` is the main feed address.\n\n"
                "Other `/wp-content/uploads/` addresses stop working.\n")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
