import { NextRequest, NextResponse } from "next/server";

const PROTECTED_PREFIXES = ["/ledger", "/reckoning", "/monograph"];
const AUTH_PAGES = ["/login", "/signup"];

export function proxy(request: NextRequest) {
  const { pathname } = request.nextUrl;
  const hasSession = request.cookies.get("reflections_session")?.value === "1";

  const isProtected = PROTECTED_PREFIXES.some(
    (prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`)
  );

  if (isProtected && !hasSession) {
    const loginUrl = new URL("/login", request.url);
    loginUrl.searchParams.set("next", pathname);
    return NextResponse.redirect(loginUrl);
  }

  const isAuthPage = AUTH_PAGES.some(
    (prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`)
  );

  if (isAuthPage && hasSession) {
    return NextResponse.redirect(new URL("/ledger", request.url));
  }

  return NextResponse.next();
}

export const config = {
  matcher: ["/ledger/:path*", "/reckoning/:path*", "/monograph/:path*", "/login", "/signup"],
};
