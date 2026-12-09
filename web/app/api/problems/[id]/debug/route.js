import { NextResponse } from "next/server";
import { currentUser } from "@/lib/auth";
import { db } from "@/lib/db";
import { getDebugBugsHtml, getProblem } from "@/lib/content";

// Danh sách lỗi đã cài (debug.yaml). Chỉ trả về khi người dùng đã AC bài này, hoặc gọi với ?reveal=1
// (giao diện chỉ gửi sau khi người học xác nhận "Xem đáp án lỗi").
export async function GET(req, { params }) {
  const user = await currentUser();
  if (!user) return NextResponse.json({ error: "Chưa đăng nhập" }, { status: 401 });
  const { id } = await params;
  const p = getProblem(id);
  if (!p?.debug) return NextResponse.json({ error: "Bài này không có danh sách lỗi" }, { status: 404 });
  const solved = !!db.prepare("SELECT 1 x FROM submissions WHERE user_id=? AND problem_id=? AND verdict='AC' LIMIT 1").get(user.id, id);
  const reveal = new URL(req.url).searchParams.get("reveal") === "1";
  if (!solved && !reveal) return NextResponse.json({ error: "Chưa AC; cần xác nhận xem đáp án" }, { status: 403 });
  return NextResponse.json({ bugs: getDebugBugsHtml(id), solved });
}
