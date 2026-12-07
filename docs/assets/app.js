/* cbi-reel-scanner docs — 판독 콘솔
   demo.json(합성 표본)으로 셀→타임코드 판독과 파라미터 계산을 보여준다. */

(function () {
  "use strict";

  var state = { data: null, cell: 0 };

  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined && text !== null) n.textContent = text;
    return n;
  }

  function hhmmss(sec) {
    var s = Math.max(0, Math.floor(sec));
    var h = Math.floor(s / 3600);
    var m = Math.floor((s % 3600) / 60);
    var r = s % 60;
    function p(n) { return (n < 10 ? "0" : "") + n; }
    return p(h) + ":" + p(m) + ":" + p(r) + " (" + s + "초)";
  }

  function renderCells() {
    var host = document.getElementById("cells");
    if (!host || !state.data) return;
    host.textContent = "";
    state.data.montage.cells.forEach(function (c, i) {
      var b = el("button");
      b.type = "button";
      b.setAttribute("aria-pressed", String(i === state.cell));
      b.setAttribute("aria-label", "행 " + c.row + " 열 " + c.col + " · " + c.timecode);
      b.addEventListener("click", function () {
        state.cell = i;
        renderCells();
        renderReadout(c);
      });
      host.appendChild(b);
    });
  }

  function renderReadout(c) {
    var host = document.getElementById("read");
    if (!host) return;
    host.textContent = "";
    host.appendChild(el("span", "", "셀 선택"));
    host.appendChild(el("b", "", "행 " + c.row + " · 열 " + c.col));
    host.appendChild(el("span", "sep", "|"));
    host.appendChild(el("span", "", "타임코드"));
    host.appendChild(el("b", "", c.timecode));
    host.appendChild(el("span", "sep", "|"));
    host.appendChild(el("span", "", "원본 위치 " + hhmmss(c.seconds)));
    host.appendChild(el("span", "sep", "|"));
    host.appendChild(el("span", "", "계산식 ((r−1)×" + state.data.montage.cols + " + c − 1) × " + state.data.montage.interval + "초"));
  }

  function renderReels() {
    var body = document.getElementById("reels");
    if (!body || !state.data) return;
    body.textContent = "";
    state.data.reels.forEach(function (r) {
      var tr = el("tr");
      tr.appendChild(el("td", "lid", r.lid));
      tr.appendChild(el("td", "", r.title || "—"));
      var st = el("td");
      var ok = r.status === "OK";
      st.appendChild(el("span", "state " + (ok ? "state--ok" : "state--fail"), ok ? "OK" : "실패"));
      tr.appendChild(st);
      tr.appendChild(el("td", "num", ok ? r.duration_s + "초" : "—"));
      tr.appendChild(el("td", "num", ok ? r.frames + "개" : "—"));
      tr.appendChild(el("td", "num", r.naid));
      tr.appendChild(el("td", "", r.note || r.error || ""));
      body.appendChild(tr);
    });
  }

  function compute(duration, interval, width) {
    var maxFrames = 240;
    var eff = interval;
    if (Math.floor(duration / interval) > maxFrames) {
      eff = Math.ceil(duration / maxFrames);
    }
    var frames = Math.floor(duration / eff);
    var cols = Math.min(8, Math.max(frames, 1));
    var rows = frames ? Math.ceil(frames / cols) : 0;
    return {
      eff: eff, frames: frames, cols: cols, rows: rows,
      w: cols * width, h: rows * Math.round(width * 0.5625)
    };
  }

  function updateCalc() {
    if (!state.data) return;
    var dur = Number(document.getElementById("dur").value);
    var iv = Number(document.getElementById("iv").value);
    var w = Number(document.getElementById("w").value);
    var r = compute(dur, iv, w);

    document.getElementById("dur-out").textContent = (dur / 60).toFixed(1) + "분";
    document.getElementById("iv-out").textContent = iv + "초";
    document.getElementById("w-out").textContent = w + "px";

    document.getElementById("c-frames").textContent = r.frames;
    document.getElementById("c-grid").textContent = r.cols + "×" + r.rows;
    document.getElementById("c-size").textContent = r.w + "×" + r.h;
    var perFrame = w * Math.round(w * 0.5625) * 0.08 / 1024;   // JPEG 근사 KB
    document.getElementById("c-weight").textContent = (r.frames * perFrame / 1024).toFixed(1);

    var note = document.getElementById("c-note");
    if (r.eff !== iv) {
      note.hidden = false;
      note.textContent = "장릴 보호: 요청 간격 " + iv + "초 → 실제 " + r.eff +
        "초로 자동 확대 (프레임 상한 240).";
    } else {
      note.hidden = true;
    }
  }

  function renderMeta() {
    var m = state.data;
    var badge = document.getElementById("badge");
    if (badge) {
      badge.textContent = "합성 표본 " + m.reels.length + "릴 · 셀 " + m.montage.cells.length;
      badge.classList.add("is-live");
    }
    var foot = document.getElementById("foot");
    if (foot) {
      foot.textContent = "몽타주 " + m.montage.width + "×" + m.montage.height + "px · 셀 " +
        m.montage.cell_w + "×" + m.montage.cell_h + "px · 간격 " + m.montage.interval + "초";
    }
    var img = document.getElementById("montage");
    if (img) {
      img.src = "data/" + m.montage.src;
      img.width = m.montage.width;
      img.height = m.montage.height;
      img.alt = "합성 몽타주 표본 — " + m.montage.cols + "열 " + m.montage.rows + "행, 각 셀에 타임코드";
    }
  }

  function boot(data) {
    state.data = data;
    renderMeta();
    renderCells();
    renderReadout(data.montage.cells[0]);
    renderReels();
    updateCalc();
  }

  document.addEventListener("DOMContentLoaded", function () {
    var y = document.getElementById("year");
    if (y) y.textContent = String(new Date().getFullYear());

    ["dur", "iv", "w"].forEach(function (id) {
      var n = document.getElementById(id);
      if (n) n.addEventListener("input", updateCalc);
    });

    fetch("data/demo.json", { cache: "no-store" })
      .then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); })
      .then(boot)
      .catch(function () {
        var host = document.getElementById("read");
        if (host) {
          host.textContent = "데모 데이터를 불러오지 못했습니다. docs/data/demo.json 이 필요합니다 — " +
            "저장소에서 python3 scripts/build_demo_data.py 로 다시 만들 수 있습니다.";
        }
      });
  });
})();
