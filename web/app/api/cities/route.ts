import { NextResponse } from "next/server";
import { listCities } from "@/lib/db";

// Never prerender this — it depends on the live database.
export const dynamic = "force-dynamic";

// Route Handler example — returns the city list as JSON.
// The /companies page itself uses a Server Component (see app/companies/page.tsx);
// this endpoint is here to demonstrate the Route Handler pattern too.
export async function GET() {
  const cities = await listCities();
  return NextResponse.json({ cities });
}