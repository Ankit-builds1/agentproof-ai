import { isDemo } from "./lib/mode";

// Keep API request streams under the route handlers' byte limits and deadlines.
// Only page requests need this extra guard against framework actions.
export const config = { matcher: "/((?!api/).*)" };

export function proxy(request: Request) {
  if (isDemo && request.method !== "GET" && request.method !== "HEAD") {
    return new Response(null, { status: 405, headers: { Allow: "GET, HEAD" } });
  }
}
