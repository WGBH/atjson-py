import HTMLSource from "@atjson/source-html";
import OffsetSource from "@atjson/offset-annotations";

function readAllStdin() {
  const CHUNK_SIZE = 4096;
  const chunks = [];
  let totalLength = 0;
  while (true) {
    const buf = new Uint8Array(CHUNK_SIZE);
    const bytesRead = Javy.IO.readSync(0, buf);
    if (bytesRead === 0) break;
    chunks.push(buf.subarray(0, bytesRead));
    totalLength += bytesRead;
  }
  const result = new Uint8Array(totalLength);
  let offset = 0;
  for (const chunk of chunks) {
    result.set(chunk, offset);
    offset += chunk.length;
  }
  return new TextDecoder().decode(result);
}

function writeStdout(str) {
  const encoded = new TextEncoder().encode(str);
  let offset = 0;
  while (offset < encoded.length) {
    const written = Javy.IO.writeSync(1, encoded.subarray(offset));
    offset += written;
  }
}

try {
  const html = readAllStdin();
  if (html && html.trim().length > 0) {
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
        return { type, start, end, attributes };
      });

    delete source["schema"];
    const annotated = { ...source, annotations };
    writeStdout(JSON.stringify(annotated));
  } else {
    writeStdout(
      JSON.stringify({
        content: "",
        contentType: "application/vnd.atjson+offset",
        annotations: [],
      })
    );
  }
} catch (e) {
  writeStdout(
    JSON.stringify({
      error: e.toString(),
      stack: e.stack,
    })
  );
}
