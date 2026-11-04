import unittest

from atjson_py.html_to_atjson import (
    ATJSON,
    html_to_atjson,
)


class TestHtmlToAtjson(unittest.TestCase):
    def test_empty_string(self):
        self.assertIsNone(html_to_atjson(""))

    def test_simple_paragraph_and_italic(self):
        html = "<p>hello <em>world</em></p>"
        result = html_to_atjson(html)
        self.assertIsInstance(result, ATJSON)
        self.assertEqual(result.content, "hello world")
        self.assertEqual(result.contentType, "application/vnd.atjson+offset")

        # Verify annotations
        ann_types = [a["type"] for a in result.annotations]
        self.assertIn("-offset-paragraph", ann_types)
        self.assertIn("-offset-italic", ann_types)

        p_ann = next(a for a in result.annotations if a["type"] == "-offset-paragraph")
        self.assertEqual(p_ann["start"], 0)
        self.assertEqual(p_ann["end"], 11)

        i_ann = next(a for a in result.annotations if a["type"] == "-offset-italic")
        self.assertEqual(i_ann["start"], 6)
        self.assertEqual(i_ann["end"], 11)

    def test_bold_and_link(self):
        html = '<p><strong>Important</strong>: check <a href="https://example.com">this link</a></p>'
        result = html_to_atjson(html)
        self.assertIsInstance(result, ATJSON)
        self.assertEqual(result.content, "Important: check this link")

        strong_ann = next(a for a in result.annotations if a["type"] == "-offset-bold")
        self.assertEqual(strong_ann["start"], 0)
        self.assertEqual(strong_ann["end"], 9)

        link_ann = next(a for a in result.annotations if a["type"] == "-offset-link")
        self.assertEqual(link_ann["start"], 17)
        self.assertEqual(link_ann["end"], 26)
        self.assertEqual(
            link_ann["attributes"].get("-offset-url"), "https://example.com"
        )

    def test_html_entities(self):
        html = "<p>Tom &amp; Jerry</p>"
        result = html_to_atjson(html)
        self.assertIsInstance(result, ATJSON)
        self.assertEqual(result.content, "Tom & Jerry")
        p_ann = result.annotations[0]
        self.assertEqual(p_ann["start"], 0)
        self.assertEqual(p_ann["end"], 11)

    def test_emoji_and_surrogate_pairs(self):
        html = "<p>Hello 👋 <em>world</em> 🚀</p>"
        result = html_to_atjson(html)
        self.assertIsInstance(result, ATJSON)
        # Verify content contains emojis
        self.assertIn("👋", result.content)
        self.assertIn("🚀", result.content)

        # In JavaScript UTF-16, 👋 is 2 code units:
        # "Hello " = 6
        # "👋" = 2
        # " " = 1
        # Total offset before world: 6 + 2 + 1 = 9
        # "world" = 5 -> [9, 14]
        i_ann = next(a for a in result.annotations if a["type"] == "-offset-italic")
        self.assertEqual(i_ann["start"], 9)
        self.assertEqual(i_ann["end"], 14)

    def test_multiple_blocks(self):
        html = "<h1>Heading</h1><p>First</p><p>Second</p>"
        result = html_to_atjson(html)
        self.assertIsInstance(result, ATJSON)
        ann_types = [a["type"] for a in result.annotations]
        self.assertIn("-offset-heading", ann_types)
        self.assertEqual(ann_types.count("-offset-paragraph"), 2)

    def test_whitespace_string(self):
        result = html_to_atjson("   \n\t  ")
        self.assertIsInstance(result, ATJSON)
        self.assertEqual(result.content, "")
        self.assertEqual(result.annotations, [])

    def test_multithreading(self):
        import concurrent.futures

        def convert(i):
            res = html_to_atjson(f"<p>Thread test <em>{i}</em></p>")
            self.assertIsNotNone(res)
            self.assertEqual(res.content, f"Thread test {i}")
            return res.content

        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
            results = list(executor.map(convert, range(20)))
        self.assertEqual(len(results), 20)


if __name__ == "__main__":
    unittest.main()
