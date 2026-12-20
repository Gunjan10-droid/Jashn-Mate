import { NextResponse } from "next/server";
import { authConfig, logout, refreshAccessSession } from "@/lib/cognito-server";

const headers = { "Cache-Control": "private, no-store" };

export async function GET() {
  if (!process.env.NEXT_PUBLIC_COGNITO_DOMAIN || !process.env.NEXT_PUBLIC_COGNITO_CLIENT_ID) {
    return NextResponse.json({ user: null }, { headers });
  }
  try {
    const access = await refreshAccessSession();
    return NextResponse.json({ user: access?.user ?? null }, { headers });
  } catch {
    return NextResponse.json({ error: "Could not check your session. Try again shortly." }, { status: 503, headers });
  }
}

export async function DELETE(request) {
  try {
    if (request.headers.get("origin") !== authConfig().origin.origin) {
      return NextResponse.json({ error: "Invalid origin." }, { status: 403, headers });
    }
    return NextResponse.json({ location: await logout() }, { headers });
  } catch {
    return NextResponse.json({ error: "Could not sign out." }, { status: 503, headers });
  }
}
