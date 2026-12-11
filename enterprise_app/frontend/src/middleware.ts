import { NextRequest, NextResponse } from "next/server";

const PORTAL_ROLE_COOKIE = "apni_portal_role";

function getLoginPathForRoute(pathname: string): string {
  if (pathname.startsWith("/admin")) return "/admin/login";
  if (pathname.startsWith("/student")) return "/student/login";
  return "/login";
}

function getDashboardForRole(role: string): string {
  if (role === "admin") return "/admin/dashboard";
  if (role === "student") return "/student/dashboard";
  return "/dashboard";
}

export function middleware(request: NextRequest) {
  const { pathname, search } = request.nextUrl;

  // Public auth entrypoints
  if (pathname === "/login" || pathname === "/admin/login" || pathname === "/student/login") {
    return NextResponse.next();
  }

  const isAdminRoute = pathname.startsWith("/admin");
  const isTeacherRoute = pathname.startsWith("/dashboard");
  const isStudentRoute = pathname.startsWith("/student");

  if (!isAdminRoute && !isTeacherRoute && !isStudentRoute) {
    return NextResponse.next();
  }

  const portalRole = request.cookies.get(PORTAL_ROLE_COOKIE)?.value;

  // Unauthenticated: redirect to matching portal login with validated internal next URL
  if (!portalRole || !["admin", "teacher", "student"].includes(portalRole)) {
    const loginUrl = request.nextUrl.clone();
    loginUrl.pathname = getLoginPathForRoute(pathname);
    loginUrl.search = `?next=${encodeURIComponent(`${pathname}${search}`)}`;
    return NextResponse.redirect(loginUrl);
  }

  // Enforce portal-role boundary at the edge (backend also verifies JWT on every API call)
  if (isAdminRoute && portalRole !== "admin") {
    const dest = request.nextUrl.clone();
    dest.pathname = getDashboardForRole(portalRole);
    dest.search = "";
    return NextResponse.redirect(dest);
  }
  if (isTeacherRoute && portalRole !== "teacher") {
    const dest = request.nextUrl.clone();
    dest.pathname = getDashboardForRole(portalRole);
    dest.search = "";
    return NextResponse.redirect(dest);
  }
  if (isStudentRoute && portalRole !== "student") {
    const dest = request.nextUrl.clone();
    dest.pathname = getDashboardForRole(portalRole);
    dest.search = "";
    return NextResponse.redirect(dest);
  }

  const response = NextResponse.next();
  response.headers.set("Cache-Control", "no-store, no-cache, must-revalidate, private");
  response.headers.set("Pragma", "no-cache");
  response.headers.set("Expires", "0");
  return response;
}

export const config = {
  matcher: ["/admin/:path*", "/dashboard/:path*", "/student/:path*"],
};
