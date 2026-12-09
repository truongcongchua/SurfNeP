// Đọc ngân hàng bài và study plan trực tiếp từ thư mục problems/ và plans/ (nguồn sự thật nằm trong git).
import fs from "node:fs";
import path from "node:path";
import YAML from "yaml";
import { marked } from "marked";
import { ROOT } from "./db";

const PROBLEMS = path.join(ROOT, "problems");
const PLANS = path.join(ROOT, "plans");

export const DIFF_ORDER = { easy: 0, medium: 1, hard: 2 };
export const DIFF_LABEL = { easy: "Dễ", medium: "Trung bình", hard: "Khó" };

export function listProblems() {
  const out = [];
  for (const id of fs.readdirSync(PROBLEMS)) {
    const metaPath = path.join(PROBLEMS, id, "meta.yaml");
    if (!fs.existsSync(metaPath)) continue;
    const m = YAML.parse(fs.readFileSync(metaPath, "utf8"));
    out.push({
      id,
      title: m.title,
      difficulty: m.difficulty,
      chapter: m.chapter,
      topics: m.topics || [],
      prerequisites: m.prerequisites || [],
      concepts: m.concepts || [],
      ref: m.ref || "",
      type: m.type,
      exam: !!m.hide_details,
      examMinutes: m.exam_minutes || null,
      debug: m.debug ? { name: m.debug.name, bugs: m.debug.bugs, pair: m.debug.pair } : null,
    });
  }
  return out.sort((a, b) => a.chapter - b.chapter || DIFF_ORDER[a.difficulty] - DIFF_ORDER[b.difficulty] || a.title.localeCompare(b.title));
}

const safeId = (id) => /^[\w-]+$/.test(id);

export function getProblem(id) {
  if (!safeId(id)) return null;
  const dir = path.join(PROBLEMS, id);
  if (!fs.existsSync(path.join(dir, "meta.yaml"))) return null;
  const meta = listProblems().find((p) => p.id === id);
  const read = (f) => (fs.existsSync(path.join(dir, f)) ? fs.readFileSync(path.join(dir, f), "utf8") : "");
  return { ...meta, statement: read("statement.md"), starter: read("starter.c") };
}

// Test mẫu công khai (tests/sample*.in + .out) để hiện ở tab Testcase. Bài dạng server không có, trả về [].
export function getSamples(id) {
  if (!safeId(id)) return [];
  const dir = path.join(PROBLEMS, id, "tests");
  if (!fs.existsSync(dir)) return [];
  return fs
    .readdirSync(dir)
    .filter((f) => /^sample.*\.in$/.test(f))
    .sort()
    .map((f) => {
      const out = path.join(dir, f.replace(/\.in$/, ".out"));
      return {
        name: f.replace(/\.in$/, ""),
        input: fs.readFileSync(path.join(dir, f), "utf8"),
        output: fs.existsSync(out) ? fs.readFileSync(out, "utf8") : "",
      };
    });
}

export function problemDir(id) {
  return safeId(id) ? path.join(PROBLEMS, id) : null;
}

// ---- Bài luyện debug ----
// meta.yaml:  debug: {name: debug-echo, bugs: 4, pair: debug-echo-client}
// debug.yaml: danh sách lỗi đã cài (chỉ hiện sau khi AC hoặc khi người học bấm xem đáp án).
export function getDebugBugs(id) {
  if (!safeId(id)) return [];
  const f = path.join(PROBLEMS, id, "debug.yaml");
  if (!fs.existsSync(f)) return [];
  const doc = YAML.parse(fs.readFileSync(f, "utf8")) || {};
  return Array.isArray(doc.bugs) ? doc.bugs : [];
}

export function getDebugBugsHtml(id) {
  return getDebugBugs(id).map((b) => ({
    id: String(b.id),
    group: String(b.group || ""),
    title: String(b.title || ""),
    lines: Array.isArray(b.lines) ? b.lines.map(Number) : [],
    symptom: marked.parseInline(String(b.symptom || ""), { async: false }),
    find: marked.parse(String(b.find || ""), { async: false }),
    fix: marked.parse(String(b.fix || ""), { async: false }),
  }));
}

function walkFiles(root, rel = "") {
  const dir = path.join(root, rel);
  if (!fs.existsSync(dir)) return [];
  return fs.readdirSync(dir, { withFileTypes: true }).flatMap((e) =>
    e.isDirectory() ? walkFiles(root, path.posix.join(rel, e.name)) : [path.posix.join(rel, e.name)]
  );
}

// Bộ tải về cho VS Code: server.c, client.c, tệp dữ liệu và công cụ trong bundle/ của cả hai bài trong cặp.
// mode "one": chỉ bên của bài này có lỗi, bên kia là bản đúng (solution.c của bài cặp). mode "both": cả hai bên có lỗi.
// Không bao giờ kèm solution.c của chính bài này hay debug.yaml.
export function buildDebugBundle(id, mode) {
  const p = getProblem(id);
  const d = p?.debug;
  if (!d || !safeId(d.pair || "") || !safeId(d.name || "")) return null;
  const pair = getProblem(d.pair);
  if (!pair) return null;
  const read = (pid, f) => fs.readFileSync(path.join(PROBLEMS, pid, f));
  const both = mode === "both";
  const server = p.type === "server" ? p : pair;
  const client = p.type === "server" ? pair : p;
  const side = (prob) => (both || prob.id === id ? "starter.c" : "solution.c");
  const files = new Map();
  for (const owner of [pair.id, id]) {   // bài này ghi đè bài cặp nếu trùng tên
    const root = path.join(PROBLEMS, owner, "bundle");
    for (const rel of walkFiles(root)) files.set(rel, fs.readFileSync(path.join(root, rel)));
  }
  files.set("server.c", read(server.id, side(server)));
  files.set("client.c", read(client.id, side(client)));
  return { name: d.name, files: [...files].map(([name, data]) => ({ name: `${d.name}/${name}`, data })) };
}

export function listPlans() {
  return fs
    .readdirSync(PLANS)
    .filter((f) => f.endsWith(".yaml"))
    .map((f) => YAML.parse(fs.readFileSync(path.join(PLANS, f), "utf8")))
    .sort((a, b) => (a.order ?? 100) - (b.order ?? 100) || a.title.localeCompare(b.title, "vi")); // `order` nhỏ đứng trước; plan chính = plans[0]
}

export function getPlan(id) {
  return listPlans().find((p) => p.id === id) ?? null;
}

export const planProblemIds = (plan) => plan.sections.flatMap((s) => s.problems.map((p) => p.id));

// Thẻ kiến thức: knowledge/<id>.md có front matter (title, chapter, ref) rồi đến nội dung Markdown.
const KNOWLEDGE = path.join(ROOT, "knowledge");

export function getConcept(id) {
  if (!safeId(id)) return null;
  const f = path.join(KNOWLEDGE, id + ".md");
  if (!fs.existsSync(f)) return null;
  const m = fs.readFileSync(f, "utf8").replace(/\r\n/g, "\n").match(/^---\n([\s\S]*?)\n---\n([\s\S]*)$/);
  if (!m) return null;
  const meta = YAML.parse(m[1]) || {};
  return { id, title: meta.title || id, chapter: meta.chapter, ref: meta.ref || "", body: m[2] };
}

export function getConcepts(ids) {
  return ids.map(getConcept).filter(Boolean);
}

// Gợi ý theo bậc: knowledge/hints.yaml, mỗi bài một danh sách Markdown (bậc 1 -> bậc cuối).
export function getHints(id) {
  if (!safeId(id)) return [];
  const f = path.join(KNOWLEDGE, "hints.yaml");
  if (!fs.existsSync(f)) return [];
  const all = YAML.parse(fs.readFileSync(f, "utf8")) || {};
  return Array.isArray(all[id]) ? all[id].map(String) : [];
}
