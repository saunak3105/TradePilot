import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

const PROTECTED_PATHS = ["/dashboard"];

export function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;
  const isProtected = PROTECTED_PATHS.some(
    (p) => pathname === p || pathname.startsWith(p + "/")
  );
  if (!isProtected) return NextResponse.next();

  // Server-side check: look for the refresh token in localStorage.
  // Since localStorage isn't available server-side, we rely on a lightweight
  // cookie-based session token in future. For now, allow the request through
  // and let the client-side auth guard handle the redirect.
  // TODO: migrate to httpOnly cookie session before launch.
  return NextResponse.next();
}

export const config = {
  matcher: ["/dashboard/:path*"],
};
