const assert = require("node:assert/strict");
const fs = require("node:fs");
const Module = require("node:module");
const path = require("node:path");
const test = require("node:test");
const ts = require("typescript");

function loadOriginPolicy() {
  const filename = path.resolve(__dirname, "../src/lib/auth/origin.ts");
  const source = fs.readFileSync(filename, "utf8");
  const compiled = ts.transpileModule(source, {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
  }).outputText;
  const loaded = new Module(filename, module);
  loaded.filename = filename;
  loaded.paths = Module._nodeModulePaths(path.dirname(filename));
  loaded._compile(compiled, filename);
  return loaded.exports.rejectCrossOriginPost;
}

const rejectCrossOriginPost = loadOriginPolicy();

test("accepts the configured public origin when TLS is terminated upstream", () => {
  const previous = process.env.APP_ORIGIN;
  process.env.APP_ORIGIN = "https://aerodk.example.com/";
  try {
    const request = new Request("http://frontend:3000/api/auth/login", {
      method: "POST",
      headers: { origin: "https://aerodk.example.com" },
    });
    assert.equal(rejectCrossOriginPost(request), null);
  } finally {
    if (previous === undefined) delete process.env.APP_ORIGIN;
    else process.env.APP_ORIGIN = previous;
  }
});

test("rejects a foreign origin without caching the rejection", async () => {
  const previous = process.env.APP_ORIGIN;
  process.env.APP_ORIGIN = "https://aerodk.example.com";
  try {
    const request = new Request("https://aerodk.example.com/api/auth/login", {
      method: "POST",
      headers: { origin: "https://attacker.example" },
    });
    const response = rejectCrossOriginPost(request);
    assert.equal(response.status, 403);
    assert.equal(response.headers.get("cache-control"), "no-store");
    assert.equal((await response.json()).error.code, "origin_rejected");
  } finally {
    if (previous === undefined) delete process.env.APP_ORIGIN;
    else process.env.APP_ORIGIN = previous;
  }
});

test("rejects missing Origin headers", () => {
  const previous = process.env.APP_ORIGIN;
  process.env.APP_ORIGIN = "https://aerodk.example.com";
  try {
    const request = new Request("https://aerodk.example.com/api/auth/login", { method: "POST" });
    assert.equal(rejectCrossOriginPost(request).status, 403);
  } finally {
    if (previous === undefined) delete process.env.APP_ORIGIN;
    else process.env.APP_ORIGIN = previous;
  }
});

test("uses the request origin when APP_ORIGIN is not configured", () => {
  const previous = process.env.APP_ORIGIN;
  delete process.env.APP_ORIGIN;
  try {
    const request = new Request("http://localhost:3000/api/auth/login", {
      method: "POST",
      headers: { origin: "http://localhost:3000" },
    });
    assert.equal(rejectCrossOriginPost(request), null);
  } finally {
    if (previous !== undefined) process.env.APP_ORIGIN = previous;
  }
});

test("accepts each explicitly configured local origin", () => {
  const previous = process.env.APP_ORIGIN;
  process.env.APP_ORIGIN = "http://localhost:3000,http://127.0.0.1:3000";
  try {
    for (const origin of ["http://localhost:3000", "http://127.0.0.1:3000"]) {
      const request = new Request("http://frontend:3000/api/auth/register", {
        method: "POST",
        headers: { origin },
      });
      assert.equal(rejectCrossOriginPost(request), null);
    }
  } finally {
    if (previous === undefined) delete process.env.APP_ORIGIN;
    else process.env.APP_ORIGIN = previous;
  }
});
