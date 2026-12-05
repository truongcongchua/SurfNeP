// Định dạng code C: "{" cùng dòng với câu lệnh, "else" xuống dòng riêng sau "}", thụt lề theo cấp ngoặc.
//   void func() {        if (x) {          if (x) {
//       // code              // code           // code
//   }                    }                 }
//                        else {            else {
//                            // code           // code
//                        }                 }
// Không đụng tới nội dung bên trong chuỗi/chú thích; chỉ sửa vị trí "{", chỗ xuống dòng của else và thụt lề.

// Thay chú thích / chuỗi / ký tự bằng dấu cách (giữ nguyên độ dài) để đếm ngoặc không bị nhiễu.
function maskAll(lines) {
  const masked = [], startInCmt = [];
  let inCmt = false;
  for (const ln of lines) {
    startInCmt.push(inCmt);
    let m = "";
    for (let i = 0; i < ln.length; i++) {
      const c = ln[i], d = ln[i + 1];
      if (inCmt) {
        if (c === "*" && d === "/") { m += "  "; i++; inCmt = false; } else m += " ";
        continue;
      }
      if (c === "/" && d === "*") { m += "  "; i++; inCmt = true; continue; }
      if (c === "/" && d === "/") { m += " ".repeat(ln.length - i); break; }
      if (c === '"' || c === "'") {
        let j = i + 1;
        while (j < ln.length && ln[j] !== c) { if (ln[j] === "\\") j++; j++; }
        for (let k = i; k <= Math.min(j, ln.length - 1); k++) m += k === i || k === j ? ln[k] : " ";
        i = j;
        continue;
      }
      m += c;
    }
    masked.push(m);
  }
  return { masked, startInCmt };
}

// Bước 1: kéo "{" đứng riêng lên dòng trước, tách "} else" thành hai dòng, thêm dấu cách trước "{".
function restructure(lines) {
  const { masked } = maskAll(lines);
  const out = [], outM = [];
  for (let i = 0; i < lines.length; i++) {
    let raw = lines[i], m = masked[i];
    const t = m.trim();

    if (t === "{" && out.length) {
      const k = out.length - 1, pm = outM[k].trimEnd();
      const codeOnly = pm.length > 0 && out[k].trimEnd().length === pm.length; // dòng trước không có chú thích cuối dòng
      if (codeOnly && !/^\s*#/.test(pm) && !/[;{}]$/.test(pm)) {
        out[k] = out[k].trimEnd() + " " + raw.trim();
        outM[k] = pm + " " + t;
        continue;
      }
    }

    if (/^\s*\}\s*else\b/.test(m)) {
      const idx = m.indexOf("else");
      out.push(raw.slice(0, idx).trimEnd());
      outM.push(m.slice(0, idx).trimEnd());
      raw = raw.slice(idx);
      m = m.slice(idx);
    }

    const cb = /^(\s*\})(?=\w)/.exec(m); // "}while" -> "} while"
    if (cb) {
      raw = raw.slice(0, cb[1].length) + " " + raw.slice(cb[1].length);
      m = m.slice(0, cb[1].length) + " " + m.slice(cb[1].length);
    }
    for (let p = m.length - 1; p > 0; p--) { // "){" -> ") {", "else{" -> "else {"
      if (m[p] === "{" && /[)\w]/.test(m[p - 1])) {
        raw = raw.slice(0, p) + " " + raw.slice(p);
        m = m.slice(0, p) + " " + m.slice(p);
      }
    }
    out.push(raw);
    outM.push(m);
  }
  return out;
}

export function formatC(text, { tabSize = 4, insertSpaces = true } = {}) {
  const eol = text.includes("\r\n") ? "\r\n" : "\n";
  const lines = restructure(text.split(/\r?\n/));
  const { masked, startInCmt } = maskAll(lines);
  const unit = insertSpaces ? " ".repeat(tabSize) : "\t";

  const frames = []; // mỗi cặp { } đang mở: { inCase, extra }
  // Số cấp thụt lề của n khung ngoài cùng; topCase=false thì bỏ phần thụt thêm của "case" ở khung trong cùng (dòng case/default).
  const lvl = (n, topCase) => {
    let l = 0;
    for (let i = 0; i < n; i++) {
      l += 1 + frames[i].extra;
      if (frames[i].inCase && (i < n - 1 || topCase)) l++;
    }
    return l;
  };
  let paren = 0, pend = 0, inHeader = false, cont = false;
  const res = [];

  for (let i = 0; i < lines.length; i++) {
    const raw = lines[i], m = masked[i], t = m.trim(), rt = raw.trim();

    if (cont) { // dòng nối tiếp của #define ... \ giữ nguyên
      res.push(raw.trimEnd());
      cont = raw.trimEnd().endsWith("\\");
      continue;
    }
    if (t.startsWith("#")) {
      res.push(rt);
      cont = rt.endsWith("\\");
      continue;
    }
    if (t === "") { // dòng trống hoặc chỉ có chú thích
      const L = lvl(frames.length, true) + pend;
      if (rt === "") res.push("");
      else if (startInCmt[i]) res.push(rt.startsWith("*") ? unit.repeat(L) + " " + rt : raw.trimEnd());
      else res.push(unit.repeat(L) + rt);
      continue;
    }

    const leadClose = t.startsWith("}");
    const isCase = frames.length > 0 && /^(case\b|default\s*:)/.test(t);
    let level = leadClose ? lvl(Math.max(frames.length - 1, 0), true)
      : isCase ? lvl(frames.length, false)
      : lvl(frames.length, true);
    let used = 0;
    if (paren > 0) level += t.startsWith(")") ? 0 : 1;
    else if (!leadClose && !isCase && pend) { level += pend; used = pend; }
    res.push(unit.repeat(level) + rt);

    if (isCase) frames[frames.length - 1].inCase = !t.endsWith("{"); // "case 1: {" thì khối { } tự lo phần thụt
    const startsHeader = /^(if|for|while|switch)\b/.test(t) || /^else\s+if\b/.test(t);
    for (const c of m) {
      if (c === "(" || c === "[") paren++;
      else if (c === ")" || c === "]") paren = Math.max(0, paren - 1);
      else if (c === "{") { frames.push({ inCase: false, extra: used }); pend = 0; used = 0; }
      else if (c === "}") frames.pop();
    }

    if (paren === 0) {
      if (/[;}{]$/.test(t)) { pend = 0; inHeader = false; }
      else if (startsHeader || inHeader) { if (t.endsWith(")")) pend++; inHeader = false; }
      else if (/^(else|do)$/.test(t)) pend++;
    } else if (startsHeader) inHeader = true;
  }
  return res.join(eol);
}

// Vùng gập/ghim theo cặp { } thật (1-based, start = dòng đầu khối, end = dòng cuối thân khối, không gồm dòng "}").
// Monaco dùng cái này cho gập code và sticky scroll (ghim đầu hàm/if/for khi cuộn), thay vì đoán theo thụt lề.
export function foldRanges(text) {
  const lines = text.split(/\r?\n/);
  const { masked } = maskAll(lines);
  const stack = [], out = [];
  masked.forEach((m, i) => {
    if (/^\s*#/.test(m)) return;
    for (let c = 0; c < m.length; c++) {
      if (m[c] === "{") {
        let s = i;
        if (m.slice(0, c).trim() === "") { // "{" đứng riêng dòng (kiểu Allman): đầu khối là dòng trước đó
          let k = i - 1;
          while (k >= 0 && masked[k].trim() === "") k--;
          if (k >= 0) s = k;
        }
        stack.push(s);
      } else if (m[c] === "}") {
        const s = stack.pop();
        if (s === undefined) continue;
        const e = m.slice(0, c).trim() === "" ? i - 1 : i;
        if (e > s) out.push({ start: s + 1, end: e + 1 });
      }
    }
  });
  return out;
}
