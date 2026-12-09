"use client";
// Bài luyện debug: thẻ tải bộ debug (ở đầu đề) và tab "Lỗi đã cài" (chỉ mở sau khi AC hoặc khi người học xác nhận xem đáp án).
import { useState } from "react";
import { Bug, Download, Loader2, Lock } from "lucide-react";
import { cn } from "@/lib/utils";

const GROUP = {
  "chay-sai": { label: "Chạy sai", cls: "text-[var(--hard)]" },
  "kho-thay": { label: "Khó thấy", cls: "text-[var(--brand)]" },
  "nguy-hiem": { label: "Nguy hiểm", cls: "text-[var(--hard)]" },
};

export function DebugDownloadCard({ problemId, dbg, isServer }) {
  const side = isServer ? "server.c" : "client.c";
  const other = isServer ? "client.c" : "server.c";
  return (
    <section className="mb-5 rounded-lg border border-[var(--line)] bg-[var(--panel)] p-3">
      <div className="flex items-center gap-2 text-sm font-medium text-[var(--title)]">
        <Bug className="size-4 text-[var(--brand)]" />
        Bài luyện debug · {dbg.bugs} lỗi cài sẵn
      </div>
      <p className="mt-1.5 text-sm text-[var(--text2)]">
        Tải về chạy bằng VS Code (WSL), tự tìm lỗi rồi dán hoặc mở file <code>{side}</code> vào khung Code để nộp.
        Bài cặp: <b>{dbg.pairTitle}</b>. Cặp chỉ xong khi cả hai bài đều AC.
      </p>
      <div className="mt-2.5 flex flex-wrap gap-2">
        <a href={`/api/problems/${problemId}/bundle?mode=one`} download
          className="inline-flex items-center gap-1.5 rounded-md bg-[var(--brand)] px-3 py-1.5 text-sm font-medium text-white hover:opacity-90">
          <Download className="size-4" /> Một bên lỗi
        </a>
        <a href={`/api/problems/${problemId}/bundle?mode=both`} download
          className="inline-flex items-center gap-1.5 rounded-md bg-[var(--chip)] px-3 py-1.5 text-sm font-medium text-[var(--title)] hover:bg-[var(--raised)]">
          <Download className="size-4" /> Cả hai bên lỗi
        </a>
      </div>
      <p className="mt-2 text-xs text-[var(--muted)]">
        Một bên lỗi: <code>{side}</code> có lỗi, <code>{other}</code> là bản đúng. Cả hai bên lỗi: giống thực tế, phải tự xác định lỗi ở phía nào
        (có thể có lỗi bù trừ nhau). Trong zip có <code>CHAY.txt</code> ghi sẵn lệnh gcc và lệnh chạy.
      </p>
    </section>
  );
}

export function DebugPanel({ problemId, dbg }) {
  const [bugs, setBugs] = useState(dbg.bugs); // null = chưa mở
  const [ask, setAsk] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  async function reveal() {
    setBusy(true); setErr("");
    try {
      const r = await fetch(`/api/problems/${problemId}/debug?reveal=1`);
      const j = await r.json();
      if (!r.ok) throw new Error(j.error || "Lỗi");
      setBugs(j.bugs);
    } catch (e) { setErr(e.message); } finally { setBusy(false); }
  }

  if (!bugs) {
    return (
      <div className="px-4 pb-6 pt-5">
        <section className="rounded-lg border border-[var(--line)] bg-[var(--panel)] p-4">
          <div className="flex items-center gap-2 text-sm font-medium text-[var(--title)]"><Lock className="size-4" /> Danh sách {dbg.bugs} lỗi đã cài</div>
          <p className="mt-1.5 text-sm text-[var(--text2)]">Danh sách tự mở sau khi bài này AC. Muốn xem trước, bạn sẽ mất cơ hội tự tìm ra lỗi.</p>
          {!ask ? (
            <button onClick={() => setAsk(true)} className="mt-3 rounded-md bg-[var(--chip)] px-3 py-1.5 text-sm text-[var(--title)] hover:bg-[var(--raised)]">Xem đáp án lỗi</button>
          ) : (
            <div className="mt-3 flex flex-wrap items-center gap-2">
              <span className="text-sm text-[var(--hard)]">Chắc chắn xem luôn đáp án?</span>
              <button onClick={reveal} disabled={busy} className="flex items-center gap-1.5 rounded-md bg-[var(--hard)] px-3 py-1.5 text-sm font-medium text-white disabled:opacity-50">
                {busy && <Loader2 className="size-4 animate-spin" />} Chắc chắn
              </button>
              <button onClick={() => setAsk(false)} className="rounded-md bg-[var(--chip)] px-3 py-1.5 text-sm text-[var(--title)]">Thôi</button>
            </div>
          )}
          {err && <p className="mt-2 text-sm text-[var(--hard)]">{err}</p>}
        </section>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-3 px-4 pb-6 pt-5">
      <div className="text-sm text-[var(--muted)]">{bugs.length} lỗi đã cài trong code khung. Số dòng tính trên code khung ban đầu.</div>
      {bugs.map((b, i) => {
        const g = GROUP[b.group];
        return (
          <section key={b.id} className="rounded-lg border border-[var(--line)] bg-[var(--panel)] p-3">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-sm font-medium text-[var(--title)]">{i + 1}. {b.title}</span>
              {g && <span className={cn("rounded-full bg-[var(--chip)] px-2 py-0.5 text-xs", g.cls)}>{g.label}</span>}
              {b.lines.length > 0 && <span className="text-xs text-[var(--muted)]">dòng {b.lines.join(", ")}</span>}
            </div>
            <div className="mt-1.5 text-sm text-[var(--text2)]">Triệu chứng: <span dangerouslySetInnerHTML={{ __html: b.symptom }} /></div>
            <div className="mt-2 text-xs font-medium text-[var(--muted)]">Cách tìm ra</div>
            <div className="lc-prose" dangerouslySetInnerHTML={{ __html: b.find }} />
            <div className="mt-2 text-xs font-medium text-[var(--muted)]">Cách sửa</div>
            <div className="lc-prose" dangerouslySetInnerHTML={{ __html: b.fix }} />
          </section>
        );
      })}
    </div>
  );
}
