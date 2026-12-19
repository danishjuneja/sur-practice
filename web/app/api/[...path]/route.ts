import { forward } from "../../proxy";

type Context = { params: Promise<{ path: string[] }> };
const songId = /^[a-f0-9]{32}$/;

async function proxy(request: Request, { params }: Context) {
  const path = (await params).path;
  const [collection, id, resource] = path;
  const allowed = collection === "songs" && (
    path.length === 1 || (
      songId.test(id ?? "") && (
        request.method === "GET" && path.length === 2 ||
        request.method === "POST" && path.length === 3 && resource === "attempts"
      )
    )
  );
  if (!allowed) return Response.json({ error: "Unknown practice route." }, { status: 404 });
  return forward(request, "/api/" + path.join("/"));
}

export const GET = proxy;
export const POST = proxy;
