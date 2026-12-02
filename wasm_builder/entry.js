import OffsetSource from "@atjson/offset-annotations";
import HTMLSource from "@atjson/source-html";

function htmlToAtjson(html) {
	if (!html || html.trim().length === 0) {
		return JSON.stringify({
			content: "",
			contentType: "application/vnd.atjson+offset",
			annotations: [],
		});
	}

	try {
		const HTMLSrc = HTMLSource.default || HTMLSource;
		const OffsetSrc = OffsetSource.default || OffsetSource;
		const source = HTMLSrc.fromRaw(html)
			.convertTo(OffsetSrc)
			.canonical()
			.toJSON();

		const annotations = (source.annotations || [])
			.filter((item) => !item.type.startsWith("-html"))
			.map((item) => {
				const { type, start, end, attributes } = item;
				return { type, start, end, attributes: attributes ?? {} };
			});

		delete source.schema;
		const annotated = { ...source, annotations };
		return JSON.stringify(annotated);
	} catch (e) {
		return JSON.stringify({
			error: e.toString(),
			stack: e.stack,
		});
	}
}

globalThis.htmlToAtjson = htmlToAtjson;
