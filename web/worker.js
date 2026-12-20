// Load the interpreter only for a custom run. The full data stays in this worker.
import { loadPyodide } from "./runtime/pyodide.mjs";

let ready;

async function initialize() {
  self.postMessage({ type: "progress", stage: "loading" });
  const [python, archive] = await Promise.all([
    loadPyodide({
      indexURL: new URL("./runtime/", import.meta.url).href,
      packages: ["pandas", "tzdata"],
      env: { TZ: "Asia/Tokyo" },
    }),
    fetch(new URL("./runtime/generator.zip", import.meta.url)).then(
      (response) => {
        if (!response.ok) throw new Error("Cannot load generator");
        return response.arrayBuffer();
      },
    ),
  ]);
  python.unpackArchive(archive, "zip");
  return python.pyimport("bridge");
}

self.onmessage = async ({ data: request }) => {
  try {
    ready ??= initialize().catch((error) => {
      ready = undefined;
      throw error;
    });
    const bridge = await ready;

    if (request.type === "generate") {
      self.postMessage({ type: "progress", stage: "generating" });
      const result = JSON.parse(
        bridge.generate(JSON.stringify(request.payload)),
      );
      self.postMessage({ type: "result", result });
    } else if (request.type === "download") {
      const file = bridge.export_file(request.kind);
      try {
        const [name, mime, data] = file.toJs();
        self.postMessage(
          { type: "file", kind: request.kind, name, mime, data },
          [data.buffer],
        );
      } finally {
        file.destroy();
      }
    }
  } catch (error) {
    // Pass the bridge's short error codes without an interpreter traceback.
    const message = String(error.message || error)
      .trim()
      .split("\n")
      .at(-1)
      .replace(/^ValueError: /, "");
    self.postMessage({ type: "error", message });
  }
};
