const assert = require("node:assert/strict");
const fs = require("node:fs");
const Module = require("node:module");
const path = require("node:path");
const test = require("node:test");
const ts = require("typescript");

const previousEnvironment = {
  APP_ORIGIN: process.env.APP_ORIGIN,
  AUTH_COOKIE_SECURE: process.env.AUTH_COOKIE_SECURE,
  DJANGO_API_URL: process.env.DJANGO_API_URL,
};
process.env.APP_ORIGIN = "https://aerodk.example.test";
process.env.AUTH_COOKIE_SECURE = "true";
process.env.DJANGO_API_URL = "https://django.example.test/api/v1";

const frontendSource = path.resolve(__dirname, "../src");
const loginRoute = loadTypeScriptModule(path.join(frontendSource, "app/api/auth/login/route.ts"));

test.after(() => {
  for (const [key, value] of Object.entries(previousEnvironment)) {
    if (value === undefined) delete process.env[key];
    else process.env[key] = value;
  }
});

function loadTypeScriptModule(filename) {
  const source = fs.readFileSync(filename, "utf8");
  const compiled = ts.transpileModule(source, {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
  }).outputText;
  const loaded = new Module(filename, module);
  loaded.filename = filename;
  loaded.paths = Module._nodeModulePaths(path.dirname(filename));
  const nativeRequire = loaded.require.bind(loaded);
  loaded.require = (specifier) => {
    if (specifier.startsWith("@/")) {
      return loadTypeScriptModule(path.join(frontendSource, `${specifier.slice(2)}.ts`));
    }
    return nativeRequire(specifier);
  };
  loaded._compile(compiled, filename);
  return loaded.exports;
}

function makeRequest(payload, origin = process.env.APP_ORIGIN) {
  return new Request("http://frontend:3000/api/auth/login", {
    method: "POST",
    headers: { origin, "content-type": "application/json" },
    body: JSON.stringify(payload),
  });
}

async function withFetch(mock, run) {
  const previous = global.fetch;
  global.fetch = mock;
  try {
    await run();
  } finally {
    global.fetch = previous;
  }
}

test("proxies credentials and sets short-lived secure HttpOnly token cookies", async () => {
  let upstreamRequest;
  await withFetch(async (url, options) => {
    upstreamRequest = { url, options };
    return Response.json({ access: "access-token", refresh: "refresh-token" });
  }, async () => {
    const response = await loginRoute.POST(makeRequest({ username: " research-user ", password: "secret" }));

    assert.equal(response.status, 200);
    assert.deepEqual(await response.json(), { ok: true });
    assert.equal(upstreamRequest.url, "https://django.example.test/api/v1/auth/token/");
    assert.deepEqual(JSON.parse(upstreamRequest.options.body), { username: "research-user", password: "secret" });
    const cookies = response.headers.getSetCookie();
    assert.equal(cookies.length, 2);
    assert.match(cookies[0], /^aerodk_access=access-token;/);
    assert.match(cookies[0], /HttpOnly/);
    assert.match(cookies[0], /Secure/);
    assert.match(cookies[0], /SameSite=lax/i);
    assert.match(cookies[0], /Path=\//);
    assert.match(cookies[0], /Max-Age=600/);
    assert.match(cookies[1], /^aerodk_refresh=refresh-token;/);
    assert.match(cookies[1], /Max-Age=86400/);
  });
});

test("rejects foreign-origin and malformed requests before contacting Django", async () => {
  let calls = 0;
  await withFetch(async () => { calls += 1; }, async () => {
    const foreign = await loginRoute.POST(makeRequest(
      { username: "research-user", password: "secret" },
      "https://attacker.example",
    ));
    assert.equal(foreign.status, 403);

    const malformed = await loginRoute.POST(makeRequest({ username: " ", password: "" }));
    assert.equal(malformed.status, 400);
    assert.equal(calls, 0);
  });
});

test("maps rate limits, invalid upstream tokens, and network errors safely", async () => {
  await withFetch(async () => new Response(null, { status: 429 }), async () => {
    const limited = await loginRoute.POST(makeRequest({ username: "user", password: "secret" }));
    assert.equal(limited.status, 429);
    assert.equal((await limited.json()).error.code, "rate_limited");
  });

  await withFetch(async () => Response.json({ access: "only-one-token" }), async () => {
    const invalid = await loginRoute.POST(makeRequest({ username: "user", password: "secret" }));
    assert.equal(invalid.status, 502);
    assert.equal(invalid.headers.getSetCookie().length, 0);
  });

  await withFetch(async () => { throw new Error("upstream unavailable"); }, async () => {
    const unavailable = await loginRoute.POST(makeRequest({ username: "user", password: "secret" }));
    assert.equal(unavailable.status, 503);
    assert.equal((await unavailable.json()).error.code, "service_unavailable");
  });
});
