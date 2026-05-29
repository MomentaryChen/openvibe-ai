import { getAdminBackendUrl } from "@/lib/backend-url";

type RouteContext = {
  params: { path: string[] };
};

const FORWARD_REQUEST_HEADERS: string[] = ["x-admin-key", "content-type"];

/**
 * Proxy admin API calls to ai-engine (server-side, no browser CORS).
 * Browser calls `/admin/api/proxy/v1/admin/...` → backend `/api/v1/admin/...`.
 */
async function proxyRequest(
  request: Request,
  context: RouteContext,
): Promise<Response> {
  const pathSegments: string[] = context.params.path ?? [];
  const subpath: string = pathSegments.join("/");
  const incomingUrl: URL = new URL(request.url);
  const targetUrl: string = `${getAdminBackendUrl()}/api/${subpath}${incomingUrl.search}`;

  const headers: Headers = new Headers();
  for (const name of FORWARD_REQUEST_HEADERS) {
    const value: string | null = request.headers.get(name);
    if (value) {
      headers.set(name, value);
    }
  }

  const init: RequestInit = {
    method: request.method,
    headers,
    cache: "no-store",
  };

  if (request.method !== "GET" && request.method !== "HEAD") {
    init.body = await request.text();
  }

  let backendResponse: Response;
  try {
    backendResponse = await fetch(targetUrl, init);
  } catch (error) {
    const message: string =
      error instanceof Error ? error.message : "Backend unreachable";
    return Response.json(
      {
        detail: `Cannot reach ai-engine at ${getAdminBackendUrl()}. ${message}`,
      },
      { status: 502 },
    );
  }

  const responseBody: ArrayBuffer = await backendResponse.arrayBuffer();
  return new Response(responseBody, {
    status: backendResponse.status,
    headers: {
      "Content-Type":
        backendResponse.headers.get("Content-Type") ?? "application/json",
    },
  });
}

export function GET(request: Request, context: RouteContext): Promise<Response> {
  return proxyRequest(request, context);
}

export function POST(request: Request, context: RouteContext): Promise<Response> {
  return proxyRequest(request, context);
}

export function PATCH(
  request: Request,
  context: RouteContext,
): Promise<Response> {
  return proxyRequest(request, context);
}

export function DELETE(
  request: Request,
  context: RouteContext,
): Promise<Response> {
  return proxyRequest(request, context);
}
