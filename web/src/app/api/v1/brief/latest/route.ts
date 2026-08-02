import { NextResponse } from "next/server";
import { getLatestBrief } from "@/lib/brief";

export const dynamic = "force-dynamic";

export async function GET() {
  const brief = await getLatestBrief();
  return NextResponse.json(brief, {
    headers: {
      "Cache-Control": "public, s-maxage=300, stale-while-revalidate=3600",
      "Access-Control-Allow-Origin": "*",
    },
  });
}
