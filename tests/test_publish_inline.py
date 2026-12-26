"""PLAN.md S2：publish._inline 的單星號斜體。

只呼叫 publish._inline 與 publish.md_to_html；不寫 docs/、不連網路、不讀 .env、不 import agent.py。
編號對應 B06 PLAN.md S2「必須涵蓋」的第 1–11 項；BoldUrlSafeTest、BoldUnchangedOutputsTest、
HrefInvariantTest 對應 B07 PLAN.md S2 的第 1–8 項（粗體 ** 不改壞網址）。
"""
import re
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
    # B07（PLAN.md「計畫內修改的驗收測試」）：粗體也保護網址，href 與裸網址裡的 ** 不再轉成
    # <strong>（S1 規則 1）；舊期待值是「粗體改壞網址」的錯誤輸出。
    def test_triple_stars_in_link_href(self):
        out = publish._inline("[t](https://ex.com/-***x***-)")
        self.assertNotIn("<em>", out)
        self.assertEqual(
            out,
            '<a href="https://ex.com/-***x***-" target="_blank">t</a>',
        )

    def test_triple_stars_in_bare_url(self):
        out = publish._inline("見 https://ex.com/-***x***- 說明")
        self.assertNotIn("<em>", out)
        self.assertEqual(
            out,
            '見 <a href="https://ex.com/-***x***-" target="_blank">'
            "https://ex.com/-***x***-</a> 說明",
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
        # B07（PLAN.md「計畫內修改的驗收測試」）：href 受保護，裡面的 ** 不再轉成 <strong>（S1 規則 1）。
        out = publish._inline("[t](https://ex.com/>-***x***-)")
        self.assertNotIn("<em>", out)
        self.assertEqual(
            out,
            '<a href="https://ex.com/>-***x***-" target="_blank">t</a>',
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
        # 第一個斷言的 <strong>／<a> 交錯來自粗體配對規則本身（B07 S1 規則 6，不在範圍內，不變）。
        # 第二個斷言（B07 PLAN.md「計畫內修改的驗收測試」）：href 受保護後，剩下的 ** 由行尾規則處理。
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
            '<strong>*<a href="https://ex.com***" target="_blank">a</a></strong>',
        )

    def test_bold_italic_wrapping_whole_link(self):
        url = "https://ex.com"
        self.assertEqual(
            publish._inline(f"***[a]({url})***"),
            f"<strong><em>{a(url, 'a')}</em></strong>",
        )

    def test_bare_url_touching_link_no_placeholder_leak(self):
        # 第 2 輪審查意見：裸網址緊貼 Markdown 連結時，占位符不可殘留。
        # B07（PLAN.md「計畫內修改的驗收測試」）：裸網址遇到 < 就結束（S1 規則 3）；
        # 舊期待值是裸網址吃進 <a 的壞掉 HTML。
        src = "https://a.com[t](https://b.com)"
        out = publish._inline(src)
        self.assertNotIn("\x00", out)
        self.assertEqual(
            out,
            '<a href="https://a.com" target="_blank">https://a.com</a>'
            '<a href="https://b.com" target="_blank">t</a>',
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


_HREF_RE = re.compile(r'href="([^"]*)"')

# B07 PLAN.md S2 第 1–6 項的輸入（第 8 項不變式用）。
B07_INPUTS = [
    "see https://ex.com/a**b**c end",  # 1
    "[x](https://ex.com/a**b**c)",  # 2
    "**bold** and https://ex.com/x**y",  # 3
    "**見 https://ex.com/a**",  # 4
    '<a href="https://ex.com/a**b**">t</a> **c**',  # 5
    "<br> **b** https://ex.com/x**y",  # 5
    "\x00 **a** 與 **b**",  # 6
    '[t](https://ex.com/"-**x**-) 與 **乙**',  # 6
]


class BoldUrlSafeTest(unittest.TestCase):
    """B07 PLAN.md S2 第 1–6 項：粗體 ** 不改壞網址。"""

    # 1
    def test_paired_stars_in_bare_url(self):
        url = "https://ex.com/a**b**c"
        self.assertEqual(
            publish._inline(f"see {url} end"),
            f"see {a(url, url)} end",
        )

    # 2
    def test_stars_in_link_href(self):
        url = "https://ex.com/a**b**c"
        self.assertEqual(publish._inline(f"[x]({url})"), a(url, "x"))

    # 3
    def test_unclosed_rule_does_not_eat_url(self):
        url = "https://ex.com/x**y"
        self.assertEqual(
            publish._inline(f"**bold** and {url}"),
            f"<strong>bold</strong> and {a(url, url)}",
        )

    # 4（S1 規則 3：網址緊接的 ** 算網址的一部分；裸網址遇到 < 就結束）
    def test_url_touching_closing_stars(self):
        url = "https://ex.com/a**"
        self.assertEqual(
            publish._inline("**見 https://ex.com/a**"),
            f"<strong>見 {a(url, url)}</strong>",
        )

    # 5
    def test_raw_anchor_href_unchanged(self):
        self.assertEqual(
            publish._inline('<a href="https://ex.com/a**b**">t</a> **c**'),
            '<a href="https://ex.com/a**b**">t</a> <strong>c</strong>',
        )

    def test_raw_tag_line_bold_still_converted_url_protected(self):
        # S1 規則 5：原始 HTML 標籤的行粗體照轉，只多了網址保護。
        url = "https://ex.com/x**y"
        out = publish._inline(f"<br> **b** {url}")
        for href in _HREF_RE.findall(out):
            self.assertNotIn("<strong>", href)
        self.assertEqual(out, f"<br> <strong>b</strong> {a(url, url)}")

    # B07 第 1 輪審查 P2：裸網址的保護範圍在 < 結束，後面的粗體照轉（S1 規則 5）。
    def test_bare_url_then_raw_tag_bold_converted(self):
        url = "https://ex.com/a"
        self.assertEqual(
            publish._inline(f"{url}<br>**b**"),
            f"{a(url, url)}<br><strong>b</strong>",
        )

    def test_bare_url_then_raw_tag_unclosed_bold_converted(self):
        url = "https://ex.com/a"
        self.assertEqual(
            publish._inline(f"{url}<br>**b"),
            f"{a(url, url)}<br><strong>b</strong>",
        )

    # 6（S1 規則 4：保護做不到時整行不轉粗體）
    def test_placeholder_char_line_left_alone(self):
        src = "\x00 **a** 與 **b**"
        out = publish._inline(src)
        self.assertEqual(out, src)
        self.assertEqual(out.count("\x00"), 1)

    def test_unbalanced_quote_in_href_bold_left_alone(self):
        out = publish._inline('[t](https://ex.com/"-**x**-) 與 **乙**')
        self.assertEqual(
            out,
            '<a href="https://ex.com/"-**x**-" target="_blank">t</a> 與 **乙**',
        )
        self.assertNotIn("\x00", out)


class BoldUnchangedOutputsTest(unittest.TestCase):
    """B07 PLAN.md S2 第 7 項：輸出與修改前逐字相同。"""

    def test_inline_samples(self):
        samples = [
            ("**粗體**", "<strong>粗體</strong>"),
            ("**粗體 到行尾", "<strong>粗體 到行尾</strong>"),
            (
                "**[x](https://ex.com/a)**",
                f"<strong>{a('https://ex.com/a', 'x')}</strong>",
            ),
            (
                "**來源：** https://ex.com/a",
                f"<strong>來源：</strong> {a('https://ex.com/a', 'https://ex.com/a')}",
            ),
            (
                "[a**b**](https://ex.com/z)",
                a("https://ex.com/z", "a<strong>b</strong>"),
            ),
            ("***粗斜體***", "<strong><em>粗斜體</em></strong>"),
            ("*斜體*", "<em>斜體</em>"),
        ]
        for src, expected in samples:
            with self.subTest(src=src):
                self.assertEqual(publish._inline(src), expected)

    def test_block_level(self):
        self.assertEqual(publish.md_to_html("* 項目"), "<ul>\n<li>項目</li>\n</ul>")
        self.assertEqual(publish.md_to_html("***"), "<hr>")


class HrefInvariantTest(unittest.TestCase):
    """B07 PLAN.md S2 第 8 項：第 1–6 項每個輸出的 href 都不含 <、>、\\x00。"""

    def test_hrefs_clean(self):
        for src in B07_INPUTS:
            out = publish._inline(src)
            for href in _HREF_RE.findall(out):
                with self.subTest(src=src, href=href):
                    self.assertNotIn("<", href)
                    self.assertNotIn(">", href)
                    self.assertNotIn("\x00", href)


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
