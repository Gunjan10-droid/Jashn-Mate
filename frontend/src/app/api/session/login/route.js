import { NextResponse } from "next/server";
import { beginLogin } from "@/lib/cognito-server";

export async function GET(request) {
  try {
    return NextResponse.redirect(await beginLogin(request.nextUrl.searchParams.get("next")));
  } catch {
    return NextResponse.redirect(new URL("/login?error=configuration", request.url));
  }
}
