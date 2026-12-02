import concurrent.futures
import importlib
import json
import unittest
from unittest.mock import patch

from pydantic import (
    BaseModel,
    ValidationError,
)

import atjson_py
from atjson_py import (
    ATJSON,
    Annotation,
    OptionalATJSON,
    __version__,
    html_to_atjson,
)

html_to_atjson_mod = importlib.import_module("atjson_py.html_to_atjson")


class TestHtmlToAtjson(unittest.TestCase):
    def test_public_exports(self):
        self.assertIsInstance(__version__, str)
        self.assertTrue(__version__)
        self.assertIn("ATJSON", atjson_py.__all__)
        self.assertIn("Annotation", atjson_py.__all__)
        self.assertIn("OptionalATJSON", atjson_py.__all__)
        self.assertIn("html_to_atjson", atjson_py.__all__)
        self.assertIs(Annotation.__name__, "Annotation")

    def test_empty_string(self):
        result = html_to_atjson("")
        self.assertEqual(result, ATJSON())
        self.assertEqual(result, ATJSON(content="", annotations=[]))
        self.assertEqual(result.content, "")
        self.assertEqual(result.annotations, [])
        self.assertFalse(bool(result))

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
        self.assertFalse(bool(result))

    def test_unclosed_nested_and_script_style_tags(self):
        unclosed = html_to_atjson("<p>Unclosed paragraph <em>with emphasis")
        self.assertIsInstance(unclosed, ATJSON)
        self.assertEqual(unclosed.content, "Unclosed paragraph with emphasis")
        ann_types = [a["type"] for a in unclosed.annotations]
        self.assertIn("-offset-paragraph", ann_types)
        self.assertIn("-offset-italic", ann_types)

        nested = html_to_atjson("<p>Start <b>bold <i>both</i></b> end</p>")
        self.assertIsInstance(nested, ATJSON)
        self.assertEqual(nested.content, "Start bold both end")
        bold_ann = next(a for a in nested.annotations if a["type"] == "-offset-bold")
        self.assertEqual((bold_ann["start"], bold_ann["end"]), (6, 15))
        italic_ann = next(
            a for a in nested.annotations if a["type"] == "-offset-italic"
        )
        self.assertEqual((italic_ann["start"], italic_ann["end"]), (11, 15))

        with_assets = html_to_atjson(
            "<style>body { color: red; }</style><p>Hello</p><script>alert(1)</script>"
        )
        self.assertIsInstance(with_assets, ATJSON)
        self.assertIn("Hello", with_assets.content)
        self.assertIn("-offset-paragraph", [a["type"] for a in with_assets.annotations])

    def test_large_document(self):
        paragraphs = "".join(
            f"<p>Paragraph {i} with <em>emphasis</em>.</p>" for i in range(1000)
        )
        result = html_to_atjson(paragraphs)
        self.assertIsInstance(result, ATJSON)
        self.assertIn("Paragraph 0 with emphasis.", result.content)
        self.assertIn("Paragraph 999 with emphasis.", result.content)
        p_count = sum(1 for a in result.annotations if a["type"] == "-offset-paragraph")
        self.assertEqual(p_count, 1000)

    def test_multithreading(self):
        def convert(i):
            res = html_to_atjson(f"<p>Thread test <em>{i}</em></p>")
            self.assertIsNotNone(res)
            self.assertEqual(res.content, f"Thread test {i}")
            return res.content

        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
            results = list(executor.map(convert, range(20)))
        self.assertEqual(len(results), 20)

    def test_js_error_response_and_recovery(self):
        ctx = html_to_atjson_mod._get_wasm_context()
        err_payload = json.dumps({"error": "synthetic js failure"}).encode("utf-8")

        def fake_html_to_atjson(store, ptr, length):
            out_ptr = ctx.alloc(store, len(err_payload))
            ctx.memory.write(store, err_payload, out_ptr)
            return (out_ptr << 32) | len(err_payload)

        broken_ctx = ctx._replace(html_to_atjson=fake_html_to_atjson)
        with (
            patch.object(
                html_to_atjson_mod, "_get_wasm_context", return_value=broken_ctx
            ),
            self.assertRaisesRegex(
                RuntimeError, "ATJSON conversion failed: synthetic js failure"
            ),
        ):
            html_to_atjson("<p>trigger</p>")

        # Healthy context continues to work
        recovered = html_to_atjson("<p>ok</p>")
        self.assertIsNotNone(recovered)
        self.assertEqual(recovered.content, "ok")

    def test_alloc_failure_resets_context_and_recovers(self):
        ctx = html_to_atjson_mod._get_wasm_context()
        bad_ctx = ctx._replace(alloc=lambda store, size: 0)

        with (
            patch.object(html_to_atjson_mod, "_get_wasm_context", return_value=bad_ctx),
            self.assertRaisesRegex(
                RuntimeError, "Failed to allocate input buffer in WASM memory"
            ),
        ):
            html_to_atjson("<p>oom</p>")

        self.assertFalse(hasattr(html_to_atjson_mod._tls, "ctx"))
        recovered = html_to_atjson("<p>recovered</p>")
        self.assertIsNotNone(recovered)
        self.assertEqual(recovered.content, "recovered")

    def test_wasm_trap_does_not_mask_exception_and_recovers(self):
        ctx = html_to_atjson_mod._get_wasm_context()

        def trapped_fn(store, ptr, length):
            raise RuntimeError("wasm trap")

        def poisoned_dealloc(store, ptr, length):
            raise AssertionError("dealloc must not run after trap")

        bad_ctx = ctx._replace(html_to_atjson=trapped_fn, dealloc=poisoned_dealloc)
        with (
            patch.object(html_to_atjson_mod, "_get_wasm_context", return_value=bad_ctx),
            self.assertRaisesRegex(RuntimeError, "^wasm trap$"),
        ):
            html_to_atjson("<p>trap</p>")

        self.assertFalse(hasattr(html_to_atjson_mod._tls, "ctx"))
        recovered = html_to_atjson("<p>after trap</p>")
        self.assertIsNotNone(recovered)
        self.assertEqual(recovered.content, "after trap")

    def test_atjson_bool(self):
        self.assertFalse(bool(ATJSON()))
        self.assertFalse(bool(ATJSON(content="")))
        self.assertTrue(bool(ATJSON(content="hello")))
        self.assertTrue(
            bool(
                ATJSON(
                    annotations=[
                        {
                            "type": "-offset-image",
                            "start": 0,
                            "end": 0,
                            "attributes": {},
                        }
                    ],
                )
            )
        )

    def test_optional_atjson_field(self):
        class Document(BaseModel):
            foo: OptionalATJSON = None
            bar: ATJSON

        bar_doc = html_to_atjson("<p>required</p>")

        for empty_input in (
            None,
            html_to_atjson(""),
            html_to_atjson("   \n\t  "),
            ATJSON(),
            {"content": "", "annotations": []},
        ):
            model = Document(foo=empty_input, bar=bar_doc)
            self.assertIsNone(model.foo)
            dumped = model.model_dump(exclude_none=True)
            self.assertNotIn("foo", dumped)
            self.assertIn("bar", dumped)

        ann_only = ATJSON(
            content="",
            annotations=[
                {
                    "type": "-offset-image",
                    "start": 0,
                    "end": 0,
                    "attributes": {},
                }
            ],
        )
        for non_empty_input in (
            ATJSON(content="hello"),
            ann_only,
            html_to_atjson("<p>hi</p>"),
        ):
            model = Document(foo=non_empty_input, bar=bar_doc)
            self.assertIsInstance(model.foo, ATJSON)
            self.assertTrue(bool(model.foo))

    def test_invalid_input_raises_validation_error(self):
        for invalid in (None, 123):
            with self.assertRaises(ValidationError):
                html_to_atjson(invalid)  # type: ignore[arg-type]


if __name__ == "__main__":
    unittest.main()
