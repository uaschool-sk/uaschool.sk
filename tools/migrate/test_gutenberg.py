import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gutenberg  # noqa: E402
import sqldump  # noqa: E402


class Ctx:
    def __init__(self):
        self.galleries = []

    def image(self, att_id, url):
        return f"img{att_id}.jpg"

    def gallery(self, items):
        self.galleries.append(items)
        return "{{< gallery >}}"

    def link(self, url):
        return url.replace("https://uaschool.sk", "")

    def post_list(self, taxonomy, term):
        return f"LIST {taxonomy} {term}"

    def file(self, att_id, href):
        return f"FILE {att_id}"


def convert(html):
    ctx = Ctx()
    return gutenberg.convert(html, ctx), ctx


class TestBlocks(unittest.TestCase):
    def test_paragraph_with_link_and_bold(self):
        md, _ = convert('<!-- wp:paragraph -->\n<p>Проєкт <strong>«Школа» </strong>'
                        'з <a href="https://www.unicef.sk/" target="_blank">UNICEF</a>.</p>\n'
                        '<!-- /wp:paragraph -->')
        self.assertEqual(md, "Проєкт **«Школа»** з [UNICEF](https://www.unicef.sk/).\n")

    def test_empty_paragraph_is_dropped(self):
        md, _ = convert("<!-- wp:paragraph -->\n<p></p>\n<!-- /wp:paragraph -->")
        self.assertEqual(md.strip(), "")

    def test_heading_loses_bold(self):
        md, _ = convert('<!-- wp:heading -->\n<h2 class="wp-block-heading"><strong>Програма</strong></h2>\n'
                        '<!-- /wp:heading -->')
        self.assertEqual(md, "## Програма\n")

    def test_gallery_collects_images_and_captions(self):
        md, ctx = convert(
            '<!-- wp:gallery {"linkTo":"none"} -->\n<figure class="wp-block-gallery">'
            '<!-- wp:image {"id":5} -->\n<figure class="wp-block-image size-large">'
            '<img src="https://uaschool.sk/wp-content/uploads/a-1024x960.jpg" alt="Діти" class="wp-image-5"/>'
            '<figcaption class="wp-element-caption">Свято</figcaption></figure>\n<!-- /wp:image -->'
            '</figure>\n<!-- /wp:gallery -->')
        self.assertEqual(md, "{{< gallery >}}\n")
        self.assertEqual(ctx.galleries, [[("img5.jpg", "Діти", "Свято")]])

    def test_standalone_image_keeps_caption(self):
        md, _ = convert('<!-- wp:image {"id":7} -->\n<figure class="wp-block-image">'
                        '<img src="x.jpg" alt="Квіти" class="wp-image-7"/>'
                        '<figcaption class="wp-element-caption">Подарунки</figcaption></figure>\n'
                        '<!-- /wp:image -->')
        self.assertEqual(md, '![Квіти](img7.jpg "Подарунки")\n')

    def test_quote_with_cite_and_internal_link(self):
        md, _ = convert('<!-- wp:quote -->\n<blockquote class="wp-block-quote"><!-- wp:paragraph -->\n'
                        '<p>Слова</p>\n<!-- /wp:paragraph --><cite><a href="https://uaschool.sk/team/">'
                        'Марія</a>, директорка</cite></blockquote>\n<!-- /wp:quote -->')
        self.assertEqual(md, "> Слова\n>\n> — [Марія](/team/), директорка\n")

    def test_pullquote_line_breaks_become_spaces(self):
        md, _ = convert('<!-- wp:pullquote -->\n<figure class="wp-block-pullquote"><blockquote>'
                        '<p>один<br>два</p></blockquote></figure>\n<!-- /wp:pullquote -->')
        self.assertEqual(md, "> один два\n")

    def test_gutentor_image(self):
        md, _ = convert('<!-- wp:gutentor/e6 {"e6Img":{"id":9,"url":"u.jpg"}} -->\n'
                        '<div><img class="normal-image" src="u.jpg" alt="Президентка"/></div>\n'
                        '<!-- /wp:gutentor/e6 -->')
        self.assertEqual(md, "![Президентка](img9.jpg)\n")

    def test_gutentor_post_list(self):
        md, _ = convert('<!-- wp:gutentor/p1 {"pTaxType":"category","pTaxTerm":[{"value":23}]} /-->')
        self.assertEqual(md, "LIST category 23\n")

    def test_classic_content_keeps_paragraphs(self):
        md, _ = convert("Перший&nbsp;абзац.\n\nДругий абзац.")
        self.assertEqual(md, "Перший абзац.\n\nДругий абзац.\n")

    def test_markdown_characters_are_escaped(self):
        md, _ = convert("<!-- wp:paragraph -->\n<p>5 * 3 [x]</p>\n<!-- /wp:paragraph -->")
        self.assertEqual(md, "5 \\* 3 \\[x\\]\n")

    def test_unknown_block_fails_loudly(self):
        with self.assertRaises(ValueError):
            convert("<!-- wp:video -->\n<figure></figure>\n<!-- /wp:video -->")


class TestSqlDump(unittest.TestCase):
    def test_unserialize_counts_utf8_bytes(self):
        value = sqldump.unserialize('a:2:{s:5:"title";s:12:"Новини";i:3;b:1;}')
        self.assertEqual(value, {"title": "Новини", 3: True})

    def test_rows_handle_escapes(self):
        sql = ("INSERT INTO `SERVMASK_PREFIX_options` VALUES "
               "(1,'blogname','It\\'s a \\\"test\\\"','yes'),(2,'x',NULL,'no');\n")
        rows = list(sqldump.rows(sql, "options"))
        self.assertEqual(rows[0], ["1", "blogname", 'It\'s a "test"', "yes"])
        self.assertEqual(rows[1], ["2", "x", None, "no"])


if __name__ == "__main__":
    unittest.main()
