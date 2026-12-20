import { NextResponse } from "next/server";
import { authConfig, finishLogin } from "@/lib/cognito-server";

export async function GET(request) {
  try {
    const target = await finishLogin(request.nextUrl.searchParams);
    return NextResponse.redirect(new URL(target, authConfig().origin));
  } catch {
    return NextResponse.redirect(new URL("/login?error=signin", request.url));
  }
}
