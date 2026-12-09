import { NextResponse } from "next/server";
import { currentUser } from "@/lib/auth";
import { buildDebugBundle } from "@/lib/content";
import { makeZip } from "@/lib/zip";

// Bộ debug tải về cho VS Code: GET /api/problems/<id>/bundle?mode=one|both
export async function GET(req, { params }) {
  const user = await currentUser();
  if (!user) return NextResponse.json({ error: "Chưa đăng nhập" }, { status: 401 });
  const { id } = await params;
  const mode = new URL(req.url).searchParams.get("mode") === "both" ? "both" : "one";
  const b = buildDebugBundle(id, mode);
  if (!b) return NextResponse.json({ error: "Bài này không có bộ debug" }, { status: 404 });
  return new NextResponse(makeZip(b.files), {
    headers: {
      "content-type": "application/zip",
      "content-disposition": `attachment; filename="${b.name}${mode === "both" ? "-both" : ""}.zip"`,
      "cache-control": "no-store",
    },
  });
}
