"""PLAN.md S2：publish._inline 的單星號斜體。

只呼叫 publish._inline 與 publish.md_to_html；不寫 docs/、不連網路、不讀 .env、不 import agent.py。
編號對應 PLAN.md S2「必須涵蓋」的第 1–11 項。
"""
import unittest

import publish


def a(href: str, text: str) -> str:
    return f'<a href="{href}" target="_blank">{text}</a>'


class ItalicBasicTest(unittest.TestCase):
    # 1
    def test_single(self):
        self.assertEqual(publish._inline("*文字*"), "<em>文字</em>")

    def test_two_in_one_line(self):
        self.assertEqual(
            publish._inline("前 *甲* 中 *乙* 後"),
            "前 <em>甲</em> 中 <em>乙</em> 後",
        )

    # 3
    def test_adjacent_chinese(self):
        self.assertEqual(publish._inline("*誰*來治理 AI"), "<em>誰</em>來治理 AI")


class ItalicWrapsLinkTest(unittest.TestCase):
    # 2
    def test_source_plain(self):
        self.assertEqual(
            publish._inline("*(Source: Bioengineer.org, October 20)*"),
            "<em>(Source: Bioengineer.org, October 20)</em>",
        )

    def test_source_with_link(self):
        url = "https://example.com/a_(b)"
        self.assertEqual(
            publish._inline(f"*(來源：[Bioengineer.org]({url}), 10 月 20 日)*"),
            f"<em>(來源：{a(url, 'Bioengineer.org')}, 10 月 20 日)</em>",
        )


class BoldUnchangedTest(unittest.TestCase):
    # 4
    def test_bold_closed(self):
        self.assertEqual(publish._inline("**粗體**"), "<strong>粗體</strong>")

    def test_bold_unclosed_end_of_line(self):
        self.assertEqual(publish._inline("**粗體 到行尾"), "<strong>粗體 到行尾</strong>")

    # 5
    def test_italic_inside_bold(self):
        self.assertEqual(
            publish._inline("**A *b* C**"),
            "<strong>A <em>b</em> C</strong>",
        )

    def test_italic_next_to_bold(self):
        self.assertEqual(
            publish._inline("*a* **B**"),
            "<em>a</em> <strong>B</strong>",
        )

    # 6
    def test_bold_italic(self):
        self.assertEqual(
            publish._inline("***粗斜體***"),
            "<strong><em>粗斜體</em></strong>",
        )


class BlockLevelTest(unittest.TestCase):
    # 7
    def test_star_bullet_still_li(self):
        self.assertEqual(publish.md_to_html("* 項目"), "<ul>\n<li>項目</li>\n</ul>")

    def test_triple_star_still_hr(self):
        self.assertEqual(publish.md_to_html("***"), "<hr>")

    def test_italic_inside_dash_bullet(self):
        self.assertEqual(
            publish.md_to_html("- *斜體* 項目"),
            "<ul>\n<li><em>斜體</em> 項目</li>\n</ul>",
        )


class StarsInUrlsTest(unittest.TestCase):
    # 8
    def test_link_href_alnum_stars(self):
        url = "https://ex.com/a*b*c"
        self.assertEqual(publish._inline(f"[t]({url})"), a(url, "t"))

    def test_bare_url_alnum_stars(self):
        url = "https://ex.com/a*b*c"
        self.assertEqual(publish._inline(url), a(url, url))

    def test_link_href_would_match_rule(self):
        # 星號兩側都不是英數字：只看規則會轉，必須靠保護 <a> 才不轉。
        url = "https://ex.com/-*x*-"
        self.assertEqual(publish._inline(f"[t]({url})"), a(url, "t"))

    def test_bare_url_would_match_rule(self):
        url = "https://ex.com/-*x*-"
        out = publish._inline(f"見 {url} 說明")
        self.assertEqual(out, f"見 {a(url, url)} 說明")
        self.assertNotIn("<em>", out)

    # 第 1 輪審查意見 1：*** 不可在網址裡產生 <em>。
    # 網址裡的 ** 會被既有的粗體規則轉成 <strong>（修改前就如此，PLAN 要求粗體輸出不變），
    # 所以這裡只檢查沒有 <em>，並與「修改前」的輸出逐字比對。
    def test_triple_stars_in_link_href(self):
        out = publish._inline("[t](https://ex.com/-***x***-)")
        self.assertNotIn("<em>", out)
        self.assertEqual(
            out,
            '<a href="https://ex.com/-<strong>*x</strong>*-" target="_blank">t</a>',
        )

    def test_triple_stars_in_bare_url(self):
        out = publish._inline("見 https://ex.com/-***x***- 說明")
        self.assertNotIn("<em>", out)
        self.assertEqual(
            out,
            '見 <a href="https://ex.com/-<strong>*x</strong>*-" target="_blank">'
            "https://ex.com/-<strong>*x</strong>*-</a> 說明",
        )

    # 第 1 輪重試審查意見：占位符不可遮住網址開頭的 ASCII 字元。
    def test_italic_followed_by_bare_url_not_converted(self):
        url = "https://example.com"
        self.assertEqual(publish._inline(f"*a*{url}"), "*a*" + a(url, url))

    def test_bold_italic_followed_by_bare_url_not_converted(self):
        url = "https://example.com"
        # ***粗斜體*** 不轉；剩下的 ** 由既有粗體規則處理（和修改前逐字相同）。
        out = publish._inline(f"***a***{url}")
        self.assertNotIn("<em>", out)
        self.assertEqual(out, "<strong>*a</strong>*" + a(url, url))

    def test_italic_followed_by_link_still_converted(self):
        # <a …> 開頭是 <，不是英數字，可以緊貼。
        url = "https://ex.com"
        self.assertEqual(
            publish._inline(f"*a*[t]({url})"),
            "<em>a</em>" + a(url, "t"),
        )

    # 第 2 輪重試審查意見：href 引號內的 > 不可讓保護提早結束。
    def test_gt_in_href_single_star(self):
        url = "https://ex.com/>-*x*-"
        self.assertEqual(publish._inline(f"[t]({url})"), a(url, "t"))

    def test_gt_in_href_triple_star(self):
        # ** 仍由既有粗體規則處理（修改前就如此）；這裡只要求不產生 <em>，並與修改前逐字相同。
        out = publish._inline("[t](https://ex.com/>-***x***-)")
        self.assertNotIn("<em>", out)
        self.assertEqual(
            out,
            '<a href="https://ex.com/>-<strong>*x</strong>*-" target="_blank">t</a>',
        )

    def test_unbalanced_quote_in_href_line_left_alone(self):
        # href 含 " 時開頭標籤無法完整保護：整行不轉，與修改前逐字相同。
        src = '[t](https://ex.com/"-*x*-) 與 *乙*'
        self.assertEqual(
            publish._inline(src),
            '<a href="https://ex.com/"-*x*-" target="_blank">t</a> 與 *乙*',
        )

    # 9
    def test_italic_in_link_text(self):
        url = "https://ex.com"
        self.assertEqual(
            publish._inline(f"[*Nature* 報導]({url})"),
            a(url, "<em>Nature</em> 報導"),
        )


class NotConvertedTest(unittest.TestCase):
    # 10
    def test_cases(self):
        for s in [
            "2*3",
            "2*3*4",
            "a * b",
            "a*b*c",
            "snake*case*x",
            "*",
            "單獨的 * 星號",
            "* 開頭有空白 *",
            "*文字",
            "文字*",
        ]:
            with self.subTest(s=s):
                self.assertEqual(publish._inline(s), s)


class NoInterleavedTagsTest(unittest.TestCase):
    # PLAN「風險與回滾」：<em> 不可跨過 <a>／<strong> 的邊界。
    def test_italic_would_cross_strong(self):
        self.assertEqual(
            publish._inline("*a **b* c**"),
            "*a <strong>b* c</strong>",
        )

    def test_italic_would_cross_anchor(self):
        url = "https://ex.com"
        self.assertEqual(
            publish._inline(f"[*a]({url})*"),
            a(url, "*a") + "*",
        )

    def test_bold_italic_would_cross_anchor(self):
        # 第 1 輪審查意見 2：*** 不可跨過 <a> 產生 <em>。
        # 剩下的 <strong> 交錯來自既有粗體規則（修改前輸出逐字相同，PLAN 要求粗體不變）。
        url = "https://ex.com"
        out = publish._inline(f"[***a]({url})***")
        self.assertNotIn("<em>", out)
        self.assertEqual(
            out,
            '<a href="https://ex.com" target="_blank"><strong>*a</a></strong>*',
        )
        out = publish._inline(f"***[a]({url}***)")
        self.assertNotIn("<em>", out)
        self.assertEqual(
            out,
            '<strong>*<a href="https://ex.com</strong>*" target="_blank">a</a>',
        )

    def test_bold_italic_wrapping_whole_link(self):
        url = "https://ex.com"
        self.assertEqual(
            publish._inline(f"***[a]({url})***"),
            f"<strong><em>{a(url, 'a')}</em></strong>",
        )

    def test_bare_url_touching_link_no_placeholder_leak(self):
        # 第 2 輪審查意見：裸網址緊貼 Markdown 連結時，占位符不可殘留。
        # 期待值＝修改前 _inline 的輸出（逐字相同）。
        src = "https://a.com[t](https://b.com)"
        out = publish._inline(src)
        self.assertNotIn("\x00", out)
        self.assertEqual(
            out,
            '<a href="https://a.com<a" target="_blank">https://a.com<a</a> '
            'href="https://b.com" target="_blank">t</a>',
        )

    def test_italic_around_touching_urls_no_placeholder_leak(self):
        out = publish._inline("*https://a.com[t](https://b.com)* 與 *乙*")
        self.assertNotIn("\x00", out)
        self.assertIn('href="https://b.com"', out)
        self.assertTrue(out.endswith("與 <em>乙</em>"))

    def test_placeholder_char_in_input_is_left_alone(self):
        self.assertEqual(publish._inline("\x00*a*"), "\x00*a*")


class AnchorTagCaseTest(unittest.TestCase):
    # 正式審核 R1-01（ANSWERS.md Q6）：HTML 標籤名不分大小寫，所有入口一致處理。
    def test_uppercase_anchor_href_unchanged(self):
        src = '<A href="https://ex.com/-*x*-">t</A>'
        self.assertEqual(publish._inline(src), src)

    def test_uppercase_href_attribute_unchanged(self):
        src = '<A HREF="https://ex.com/-*x*-">t</a>'
        self.assertEqual(publish._inline(src), src)

    def test_uppercase_anchor_triple_star_no_em(self):
        out = publish._inline('<A href="https://ex.com/-***x***-">t</A>')
        self.assertNotIn("<em>", out)

    # 下列 4 個測試的期待值在 Q8 新規則後由「轉成 <em>」改為「整行原樣」：
    # 原始文字含 HTML 標籤的行一律不做斜體（ANSWERS.md Q8 唐老師裁決）。href 仍然不變。
    def test_mixed_case_lower_open_upper_close(self):
        src = '*<a href="https://ex.com/-*y*-">t</A>*'
        self.assertEqual(publish._inline(src), src)

    def test_mixed_case_upper_open_lower_close(self):
        src = '*<A href="https://ex.com/-*y*-">t</a>*'
        self.assertEqual(publish._inline(src), src)

    def test_italic_wraps_uppercase_link(self):
        src = '*(來源：<A href="https://ex.com/-*y*-">X</A>, 10 月 20 日)*'
        self.assertEqual(publish._inline(src), src)

    def test_italic_would_cross_uppercase_anchor(self):
        src = '<A href="https://ex.com">*a</A>*'
        self.assertEqual(publish._inline(src), src)

    def test_uppercase_strong_em_balance(self):
        # 原始 HTML 標籤的行整行不轉（Q8）；大小寫成對檢查本身由下面經由粗體產生的 <strong> 測到。
        self.assertEqual(
            publish._inline("*a <STRONG>b</strong>*"),
            "*a <STRONG>b</strong>*",
        )
        self.assertEqual(
            publish._inline("*a **b** c*"),
            "<em>a <strong>b</strong> c</em>",
        )
        self.assertEqual(publish._inline("*a <EM>b*"), "*a <EM>b*")

    def test_uppercase_anchor_unbalanced_quote_line_left_alone(self):
        src = '<A href="https://ex.com/"-*x*-">t</A> 與 *乙*'
        self.assertEqual(publish._inline(src), src)


class RawHtmlLineTest(unittest.TestCase):
    # 正式複審 R2-01／ANSWERS.md Q8 唐老師裁決：原始文字（連結轉換前）含 <[A-Za-z/] 的行，
    # 整行不做斜體與粗斜體（<!-- 不算），原樣交給既有的粗體與裸網址處理。
    def test_area_href_unchanged(self):
        src = '<area href="https://ex.com/-*x*-">'
        self.assertEqual(publish._inline(src), src)

    def test_slash_separated_anchor_unchanged(self):
        src = '<a/href="https://ex.com/-*x*-">t</a>'
        self.assertEqual(publish._inline(src), src)

    def test_img_src_line_unchanged(self):
        src = '<img src="https://ex.com/-*x*-"> 與 *乙*'
        self.assertEqual(publish._inline(src), src)

    def test_uppercase_img_unchanged(self):
        src = '<IMG SRC="https://ex.com/-*x*-"> *乙*'
        self.assertEqual(publish._inline(src), src)

    def test_closing_tag_line_unchanged(self):
        src = "</x> *乙*"
        self.assertEqual(publish._inline(src), src)

    def test_raw_tag_line_no_bold_italic(self):
        # ***粗斜體*** 也不轉；剩下的 ** 照既有粗體規則（與修改前逐字相同）。
        out = publish._inline("<br> ***a***")
        self.assertNotIn("<em>", out)
        self.assertEqual(out, "<br> <strong>*a</strong>*")

    def test_html_comment_line_still_italic(self):
        self.assertEqual(
            publish._inline("<!-- 註解 --> *乙*"),
            "<!-- 註解 --> <em>乙</em>",
        )

    def test_markdown_link_line_still_italic(self):
        url = "https://ex.com"
        self.assertEqual(
            publish._inline(f"[*x*]({url}) 與 *乙*"),
            a(url, "<em>x</em>") + " 與 <em>乙</em>",
        )

    def test_bare_url_line_still_italic(self):
        url = "https://ex.com"
        self.assertEqual(
            publish._inline(f"見 {url} 與 *乙*"),
            f"見 {a(url, url)} 與 <em>乙</em>",
        )

    def test_less_than_not_a_tag_still_italic(self):
        self.assertEqual(publish._inline("a < b 與 *乙*"), "a < b 與 <em>乙</em>")


class RegressionSamplesTest(unittest.TestCase):
    # 11：修改前 _inline（main 15feafb）的輸出，逐字比對。
    SAMPLES = [
        ("沒有任何標記", "沒有任何標記"),
        (
            "[OpenAI](https://openai.com/blog)",
            '<a href="https://openai.com/blog" target="_blank">OpenAI</a>',
        ),
        (
            "[Story](https://en.wikipedia.org/wiki/Story_(AI))",
            '<a href="https://en.wikipedia.org/wiki/Story_(AI)" target="_blank">Story</a>',
        ),
        (
            "See https://example.com/x now",
            'See <a href="https://example.com/x" target="_blank">https://example.com/x</a> now',
        ),
        ("**Bold** text", "<strong>Bold</strong> text"),
        ("**Unclosed bold", "<strong>Unclosed bold</strong>"),
        (
            "**[OpenAI](https://openai.com)** launches",
            '<strong><a href="https://openai.com" target="_blank">OpenAI</a></strong> launches',
        ),
    ]

    def test_samples(self):
        for src, expected in self.SAMPLES:
            with self.subTest(src=src):
                self.assertEqual(publish._inline(src), expected)


if __name__ == "__main__":
    unittest.main()
