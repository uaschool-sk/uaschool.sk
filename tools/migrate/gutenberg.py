"""Convert WordPress post HTML (Gutenberg blocks or classic) to Markdown.

convert(html, ctx) returns Markdown text. `ctx` supplies three callbacks:

    ctx.image(att_id, url)  -> file name of the image inside the page bundle
    ctx.gallery(items)      -> called with [(file_name, alt, caption)], returns
                               the Markdown to put where the gallery was
    ctx.link(url)           -> the URL to write for a link target

Only the block types this site uses are handled; anything else raises, so a
new block type cannot be dropped without notice.
"""

import json
import re
from html import unescape
from html.parser import HTMLParser

BLOCK = re.compile(r"<!-- (/?)wp:([a-z0-9/-]+)(?: (\{.*?\}))? (/?)-->", re.S)


def blocks(html):
    """Split into top-level (name, attrs, inner_html) tuples.

    Text outside any block comes back with name None.
    """
    out, depth, start, pos = [], 0, None, 0
    cur = None
    for m in BLOCK.finditer(html):
        closing, name, attrs, selfclose = m.groups()
        if depth == 0 and not closing:
            loose = html[pos:m.start()]
            if loose.strip():
                out.append((None, {}, loose))
        if selfclose:
            if depth == 0:
                out.append((name, json.loads(attrs or "{}"), ""))
                pos = m.end()
            continue
        if not closing:
            if depth == 0:
                cur = (name, json.loads(attrs or "{}"))
                start = m.end()
            depth += 1
        else:
            depth -= 1
            if depth == 0:
                out.append((cur[0], cur[1], html[start:m.start()]))
                pos = m.end()
    tail = html[pos:]
    if tail.strip():
        out.append((None, {}, tail))
    return out


def _escape(text):
    text = text.replace("\\", "\\\\")
    for ch in "*[]<`":
        text = text.replace(ch, "\\" + ch)
    return text


class _Inline(HTMLParser):
    """Turn inline HTML into Markdown. Block tags become paragraph breaks."""

    def __init__(self, ctx, br):
        super().__init__(convert_charrefs=True)
        self.ctx, self.br = ctx, br
        self.out = []
        self.links = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("strong", "b"):
            self.out.append("**")
        elif tag in ("em", "i"):
            self.out.append("*")
        elif tag == "br":
            self.out.append(self.br)
        elif tag == "a":
            self.links.append(self.ctx.link(a.get("href", "")))
            self.out.append("[")
        elif tag in ("p", "div", "figure", "blockquote"):
            self.out.append("\n\n")

    def handle_endtag(self, tag):
        if tag in ("strong", "b"):
            self.out.append("**")
        elif tag in ("em", "i"):
            self.out.append("*")
        elif tag == "a":
            self.out.append(f"]({self.links.pop()})")
        elif tag in ("p", "div", "figure", "blockquote"):
            self.out.append("\n\n")

    def handle_data(self, data):
        self.out.append(_escape(data))


def inline(html, ctx, br=" "):
    p = _Inline(ctx, br)
    p.feed(html)
    p.close()
    text = "".join(p.out).replace("\xa0", " ")
    # Drop emphasis markers that wrap only spaces.
    text = re.sub(r"\*\*(\s*)\*\*", r"\1", text)
    paras = []
    for para in re.split(r"\n\s*\n", text):
        para = re.sub(r"[ \t]+", " ", para).strip()
        # Markdown needs bold markers next to the words: "**a **b" -> "**a** b".
        para = re.sub(r"\*\*(\s*)(.*?)(\s*)\*\*", r"\1**\2**\3", para)
        if para:
            paras.append(para)
    return "\n\n".join(paras)


def _imgs(html):
    """Yield (att_id, src, alt, caption) for each <img> in a gallery."""
    for fig in re.finditer(r"<figure class=\"wp-block-image.*?</figure>", html, re.S):
        f = fig.group()
        img = re.search(r"<img [^>]*>", f).group()
        src = re.search(r'src="([^"]+)"', img).group(1)
        alt = unescape(re.search(r'alt="([^"]*)"', img).group(1))
        m = re.search(r'wp-image-(\d+)', img)
        att = int(m.group(1)) if m else None
        cap = re.search(r"<figcaption[^>]*>(.*?)</figcaption>", f, re.S)
        caption = unescape(re.sub(r"<[^>]+>", "", cap.group(1))).strip() if cap else ""
        yield att, src, alt.strip(), caption


def _md_image(name, alt, caption=""):
    alt = alt.replace("]", "").replace("[", "")
    title = f' "{caption}"' if caption else ""
    return f"![{alt}]({name}{title})"


def convert(html, ctx):
    parts = []
    for name, attrs, inner in blocks(html):
        if name is None:
            # Classic editor content: wpautop splits paragraphs on blank lines.
            text = inline(inner.replace("\r", ""), ctx, br=" ")
            if "[gallery" in inner:
                raise ValueError("gallery shortcode must be handled by caller")
            if text:
                parts.append(text)
        elif name == "paragraph":
            text = inline(inner, ctx, br=" ")
            if text:
                parts.append(text)
        elif name == "heading":
            level = attrs.get("level", 2)
            text = inline(inner, ctx).replace("**", "")
            parts.append("#" * level + " " + text)
        elif name in ("quote", "pullquote"):
            cite = re.search(r"<cite>(.*?)</cite>", inner, re.S)
            body = re.sub(r"<cite>.*?</cite>", "", inner, flags=re.S)
            body = re.sub(r"<!-- /?wp:[^>]*-->", "", body)
            text = inline(body, ctx, br=" ")
            lines = text.split("\n")
            if cite:
                lines += ["", "— " + inline(cite.group(1), ctx)]
            parts.append("\n".join("> " + ln if ln else ">" for ln in lines))
        elif name == "gallery":
            items = []
            for att, src, alt, caption in _imgs(inner):
                items.append((ctx.image(att, src), alt, caption))
            parts.append(ctx.gallery(items))
        elif name == "image":
            for att, src, alt, caption in _imgs(inner):
                parts.append(_md_image(ctx.image(att, src), alt, caption))
        elif name == "gutentor/e6":
            img = attrs["e6Img"]
            alt = re.search(r'alt="([^"]*)"', inner)
            alt = unescape(alt.group(1)) if alt else img.get("alt", "")
            parts.append(_md_image(ctx.image(img["id"], img["url"]), alt))
        elif name == "gutentor/p1":
            term = attrs["pTaxTerm"][0]["value"]
            parts.append(ctx.post_list(attrs["pTaxType"], term))
        elif name == "file":
            parts.append(ctx.file(attrs["id"], attrs["href"]))
        else:
            raise ValueError(f"unhandled block {name}")
    return "\n\n".join(parts) + "\n"
