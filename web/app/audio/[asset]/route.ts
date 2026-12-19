import { forward } from "../../proxy";

type Context = { params: Promise<{ asset: string }> };

async function proxy(request: Request, { params }: Context) {
  const { asset } = await params;
  if (!/^[a-f0-9]{32}$/.test(asset)) return new Response(null, { status: 404 });
  return forward(request, "/audio/" + asset);
}

export const GET = proxy;
export const HEAD = proxy;
