const inputHeaders = ["content-type", "content-length", "range", "if-range", "if-none-match", "if-modified-since"];
const outputHeaders = ["content-type", "content-length", "content-range", "accept-ranges", "etag", "last-modified", "cache-control"];

export async function forward(request: Request, path: string) {
  const host = request.headers.get("host") || new URL(request.url).host;
  if (!/^(localhost|127\.0\.0\.1|\[::1\])(?::\d+)?$/i.test(host)) {
    return Response.json({ error: "The practice server accepts local requests only." }, { status: 403 });
  }
  const origin = request.headers.get("origin");
  if (request.method === "POST" && origin && origin !== new URL(request.url).protocol + "//" + host) {
    return Response.json({ error: "Upload must come from this studio." }, { status: 403 });
  }

  const headers = new Headers({ "accept-encoding": "identity" });
  for (const name of inputHeaders) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }

  try {
    const upstream = new URL(path, process.env.SUR_API_ORIGIN ?? "http://127.0.0.1:8765");
    const init: RequestInit & { duplex?: "half" } = {
      method: request.method, headers, redirect: "manual", cache: "no-store", signal: request.signal,
    };
    if (request.body) {
      init.body = request.body;
      init.duplex = "half";
    }
    const response = await fetch(upstream, init);
    const responseHeaders = new Headers();
    for (const name of outputHeaders) {
      const value = response.headers.get(name);
      if (value) responseHeaders.set(name, value);
    }
    return new Response(response.body, { status: response.status, headers: responseHeaders });
  } catch {
    return Response.json({ error: "The practice server is unavailable. Please retry." }, { status: 502 });
  }
}
