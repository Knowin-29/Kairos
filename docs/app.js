"use strict";
const $ = (id) => document.getElementById(id);
const langNodes = Array.from(document.querySelectorAll("[data-zh]"));
langNodes.forEach((el) => (el.dataset.en = el.textContent));
const langParam = new URL(location.href).searchParams.get("lang");
let zh = langParam === "zh";
if (!langParam) {
  try {
    zh = localStorage.getItem("kairos-lang") === "zh";
  } catch {}
}
const t = (en, cn) => (zh ? cn : en);
const fmt = (value) => value.toLocaleString("en-US");
const delta = (value) => (value > 0 ? "+" : "") + fmt(value);
const clips = {
  bowl: {
    frames: [-40, -15, 0, 8, 13, 18],
    title: ["Replan after eight steps", "等待八步后重新规划"],
    note: [
      "Step 0 marks the first release trigger. The last frame shows the bowl at +18, two steps before scoring.",
      "以松爪触发点为第 0 步。画面记录到第 18 步，碗在第 20 步判定时已经放稳。",
    ],
    subject: ["placing a bowl on the plate", "把碗放到盘中"],
  },
  room: {
    frames: [-40, -15, 0, 5, 10, 15, 20],
    title: ["Execute the original plan", "立即执行原计划"],
    note: [
      "The robot executes the original plan at step 0. The soup can settles in the basket by +20.",
      "机器人在第 0 步执行原计划，罐头在第 20 步判定时已经稳稳落入篮中。",
    ],
    subject: ["placing a soup can in the basket", "把罐头放进篮中"],
  },
};
let scene = "bowl",
  suite = "room",
  controlRate = 50,
  geoRate = 10;
let poster = true;
let timer = null,
  data;
function pressed(id, attr, val) {
  for (const b of $(id).querySelectorAll("button"))
    b.setAttribute("aria-pressed", String(b.dataset[attr] === String(val)));
}
function frame() {
  const clip = clips[scene],
    i = Number($("frame").value),
    step = clip.frames[i];
  const stamp =
    step === 0
      ? t("Trigger", "松爪触发点")
      : (step < 0 ? "−" : "+") + Math.abs(step) + t(" steps", " 步");
  $("tick").textContent = stamp;
  $("frame").setAttribute("aria-valuetext", stamp);
  for (const v of ["main", "wrist"]) {
    const img = $(v + "Camera");
    img.src = "assets/" + scene + "/" + v + "-" + i + ".png";
    img.alt = t(
      (v === "main" ? "Main" : "Wrist") + " camera, " + clip.subject[0] + ", " + stamp,
      (v === "main" ? "主" : "腕部") + "相机，" + clip.subject[1] + "，" + stamp,
    );
  }
}
function playState() {
  $("play").setAttribute(
    "aria-label",
    timer ? t("Pause replay", "暂停回放") : t("Play replay", "播放回放"),
  );
  $("play")
    .querySelector("path")
    .setAttribute("d", timer ? "M4 3h4v14H4zM12 3h4v14h-4z" : "M5 3L17 10 5 17Z");
}
function stop() {
  clearInterval(timer);
  timer = null;
  playState();
}
function showClip() {
  const c = clips[scene];
  pressed("scenes", "scene", scene);
  $("frame").max = c.frames.length - 1;
  $("frame").setAttribute(
    "aria-label",
    t("Saved frame relative to the first release trigger", "相对于松爪触发点的记录帧"),
  );
  $("demoTitle").textContent = t(...c.title);
  $("demoText").textContent = t(...c.note);
  $("win").textContent = t("✓ Settled by +20", "✓ 20 步内放稳");
  playState();
  frame();
}
$("play").onclick = () => {
  if (timer) {
    stop();
    return;
  }
  if (poster || +$("frame").value === +$("frame").max) $("frame").value = 0;
  poster = false;
  frame();
  timer = setInterval(() => {
    $("frame").value = +$("frame").value + 1;
    frame();
    if (+$("frame").value >= +$("frame").max) stop();
  }, 680);
  playState();
};
$("frame").oninput = () => {
  poster = false;
  stop();
  frame();
};
document.addEventListener("visibilitychange", () => {
  if (document.hidden) stop();
});
for (const b of $("scenes").querySelectorAll("button"))
  b.onclick = () => {
    stop();
    scene = b.dataset.scene;
    poster = true;
    $("frame").value = 2;
    showClip();
  };
function rateButtons(id, onChange) {
  for (const pct of [5, 10, 20, 50]) {
    const b = document.createElement("button");
    b.textContent = pct + "%";
    b.dataset.rate = pct;
    b.onclick = () => onChange(pct);
    $(id).append(b);
  }
}
function bar(label, value, width, kind, note) {
  return (
    '<div class="bar"><div class="barTitle"><b>' +
    label +
    "</b><b>" +
    value +
    '</b></div><div class="track" aria-hidden="true"><i class="' +
    kind +
    '" style="width:' +
    width +
    '%"></i></div><small>' +
    note +
    "</small></div>"
  );
}
function control() {
  const s = data[suite],
    r = s.budgets.find((x) => x.pct === controlRate);
  if (callsByWindow) {
    const a=callsByWindow[suite][controlRate].signed, c=intervalsByWindow[suite][controlRate];
    const headings=t(["Quota","20 steps","40 steps","Final","Calls","Successes"],["名额分配","20 步","40 步","最终","调用数","成功数"]);
    const rows=[a.separate_quota,a.pooled_quota], initial=s.windows.reduce((v,w)=>v+w.passes[0],0);
    $("poolRows").innerHTML="<thead><tr>"+headings.map(v=>'<th scope="col">'+v+"</th>").join("")+"</tr></thead><tbody>"+
      rows.map((x,i)=>'<tr><th scope="row">'+t(["Separate","Pooled"],["分窗定额","共享总额"])[i]+"</th>"+
       [...x.allocation,x.calls,fmt(initial+x.gain)+" / "+fmt(c.n)].map(v=>"<td>"+v+"</td>").join("")+"</tr>").join("")+"</tbody>";
    $("poolDetail").textContent=t("Success count · ", "成功数变化 ")+delta(c.extra)+
      t("  /  change in attainable maximum ", "  /  理论上限变化 ")+delta(c.constraint)+
      t("  /  reduction in assignment loss ", "  /  分配损失减少 ")+delta(c.assignment)+
      t(". Success rate change ","。成功率变化 ")+c.pp.toFixed(2)+t(" pp, 95% CI ["," 个百分点，95% 区间 [")+c.ci95.map(v=>v.toFixed(2)).join(", ")+"]";
  }
  pressed("suites", "suite", suite);
  pressed("controlRates", "rate", controlRate);
  const info = (n) =>
    t("Net settlements vs. acting now · " + delta(n), "相对立即执行的净成功次数 · " + delta(n));
  $("spend").innerHTML =
    bar(
      t("Mandatory quota", "必须用满"),
      t(r.allowed + " calls", r.allowed + " 次请求"),
      100,
      "",
      info(r.quota),
    ) +
    bar(
      t("Optional cap", "按需使用"),
      t(r.used + " calls", r.used + " 次请求"),
      (100 * r.used) / r.allowed,
      "cap",
      info(r.cap),
    );
  $("controlValue").textContent = delta(r.saved);
  const fewer = r.allowed - r.used;
  let detail;
  if (!fewer)
    detail = t(
      "Both rules make all " + r.used + " calls and achieve the same success count.",
      "两条规则都用满 " + r.used + " 次请求，成功次数相同。",
    );
  else if (!r.saved)
    detail = t(
      "The cap saves " + fewer + " calls and preserves every placement outcome.",
      "按需使用节省 " + fewer + " 次请求，每个起点的放置结果保持一致。",
    );
  else
    detail = t(
      (r.saved === 1 ? "additional success" : "additional successes") +
        " with " +
        fmt(fewer) +
        " fewer calls. Skipping these calls avoids " +
        r.avoided_harms +
        (r.avoided_harms === 1 ? " harm" : " harms") +
        " and forgoes " +
        r.forgone_rescues +
        " " +
        (r.forgone_rescues === 1 ? "rescue." : "rescues."),
      "次额外成功，节省 " +
        fewer +
        " 次请求。跳过这些请求避免了 " +
        r.avoided_harms +
        " 次由对变错，同时放弃了 " +
        r.forgone_rescues +
        " 次纠错机会。",
    );
  $("controlDetail").textContent = detail;
  const ci = r.ci.map((v) => v.toFixed(2)).join(", ");
  $("controlCI").textContent = t(
    "Change in success rate · " + r.pp.toFixed(3) + " pp, 95% CI [" + ci + "]",
    "成功率变化 " + r.pp.toFixed(3) + " 个百分点，95% 区间 [" + ci + "]",
  );
  $("controlFoot").textContent = t(
    "Across " +
      s.n +
      " " +
      (suite === "room" ? "Room" : "Bowl") +
      " starts and three deadlines (" +
      fmt(3 * s.n) +
      " outcomes). Quotas round down per fold and deadline. Intervals come from 2,000 stratified task resamples, keeping the ranking and assignments fixed.",
    "共有 " +
      s.n +
      " 个起点和 3 个截止时间，共 " +
      fmt(3 * s.n) +
      " 个结果。各折、各时间窗内分别向下取整。区间来自 2,000 次按任务分层重采样，保持排序和分配固定。",
  );
}
function bound() {
  const n = data.room.eligible,
    w = data.room.windows[0],
    k = +$("requests").value;
  const rescued = Math.min(k, w.rescues),
    harm = Math.max(0, k - (n - w.harms));
  $("volume").textContent = k + " / " + n;
  const groups = [
    [w.rescues, "#588340", t("rescue", "挽回")],
    [n - w.rescues - w.harms, "#8e82aa", t("ties", "持平")],
    [w.harms, "#bd6544", t("harms", "受损")],
  ];
  $("legend").innerHTML = groups
    .map(([count, c, name]) => '<span style="--fill:' + c + '">' + count + " " + name + "</span>")
    .join("");
  let j = 0;
  $("matrix").innerHTML = groups
    .map(([n, c]) =>
      Array.from(
        { length: n },
        () => '<i style="--fill:' + c + '" class="' + (j++ < k ? "selected" : "") + '"></i>',
      ).join(""),
    )
    .join("");
  $("explain").textContent = t(
    "Best net gain · exact quota " +
      delta(rescued - harm) +
      " / optional cap " +
      delta(rescued) +
      ". The quota forces " +
      harm +
      " harmful " +
      (harm === 1 ? "request." : "requests."),
    "最优净收益 · 定额 " +
      delta(rescued - harm) +
      " / 上限 " +
      delta(rescued) +
      "。达到定额至少会触发 " +
      harm +
      " 次有害请求。",
  );
}
let factorResults, callsByWindow, intervalsByWindow;
let selector = "augmented_ridge";
const selectors = [
  ["augmented_ridge", "Single ridge, same inputs", "同输入单回归"],
  ["risk", "Failure risk, metadata", "元数据失败风险"],
  ["signed", "Signed ridge, metadata", "元数据收益回归"],
  ["metadata", "Factored, metadata", "仅元数据分解"],
  ["frequency", "Change rate only", "仅估计变化率"],
  ["direction", "Direction only", "仅估计变化方向"],
  ["rescue", "Rescues only", "仅计算纠正"],
  ["unconditional", "Two separate events", "独立估计两类变化"],
  ["no_depth", "Omit depth input", "去掉显式深度"],
  ["no_ray", "Omit absolute ray", "去掉射线绝对值"],
  ["no_residual", "Omit projection error", "去掉投影偏差"],
  ["no_aspect", "Omit log aspect ratio", "去掉框宽高比"],
  ["no_direct", "Omit first estimate", "去掉首次预测"],
  ["augmented_risk", "Failure risk, same inputs", "同输入失败风险"],
];
function locationChart() {
  if (!factorResults) return;
  const options = $("rankChoice");
  options.replaceChildren(...selectors.map(([k,en,cn]) => new Option(t(en,cn), k)));
  options.value = selector;
  const g = data.geometry, r = factorResults.rotations["1"].quotas[geoRate],
    s = r.methods.factored, d = r.methods[selector],
    ref = g.budgets.find(row => row.pct === geoRate), gap = s.net - d.net;
  pressed("geoRates", "rate", geoRate);
  $("kCount").textContent = t(
    fmt(r.k) + " switches · " + fmt(g.n) + " targets",
    fmt(r.k) + " 次切换 · " + fmt(g.n) + " 个目标",
  );
  const note = m => t(m.rescues + " corrected − " + m.harms + " lost",
                      "纠正 " + m.rescues + " 个，损失 " + m.harms + " 个");
  const max = Math.max(s.net, d.net, ref.random);
  $("gain").innerHTML =
    bar(t("Factored gain", "分解收益"), delta(s.net), s.net / max * 100, "", note(s)) +
    bar(options.selectedOptions[0].text, delta(d.net), d.net / max * 100, "risk", note(d)) +
    bar(t("Random", "随机排序"), "+" + ref.random.toFixed(1), ref.random / max * 100,
      "random", t("Expected net gain", "净增正确数的期望值"));
  $("geoValue").textContent = delta(gap);
  $("geoDetail").textContent = t(
    "correct centers relative to the selected ranking. " +
      fmt(g.direct + s.net) + " vs. " + fmt(g.direct + d.net) + " at the same switch count.",
    "个目标。相同切换次数下，分解收益定位正确 " +
       fmt(g.direct + s.net) + " 个，对照组定位正确 " + fmt(g.direct + d.net) + " 个。");
  if (geoRate === 10) {
    const interval = d.ci95_pp.slice().reverse().map(v => (-v).toFixed(3)).join(", ");
    $("geoCI").textContent = t("Difference in accuracy · ", "准确率差值 ") +
      (-d.relative_pp).toFixed(3) + t(" pp, 95% CI ["," 个百分点，95% 区间 [") + interval + "]";
  } else {
    $("geoCI").textContent = t("Corrections · ", "纠正数差值 ") + delta(s.rescues - d.rescues) +
       t("  /  Lost successes · ", "  /  损失数差值 ") + delta(s.harms - d.harms);
  }
  const cols = t(["Rate", "Switches", "Factored", "Selected", "Random", "Difference"],
                 ["切换比例", "切换次数", "分解收益", "所选对照", "随机排序", "差值"]);
  $("breakdown").innerHTML = "<thead><tr>" +
    cols.map(x => '<th scope="col">' + x + "</th>").join("") + "</tr></thead><tbody>" +
    g.budgets.map(x => {
      const a=factorResults.rotations["1"].quotas[x.pct].methods;
      return '<tr><th scope="row">' + x.pct + "%</th>" + [fmt(x.k), delta(a.factored.net),
        delta(a[selector].net), "+" + x.random.toFixed(1), delta(a.factored.net-a[selector].net)]
        .map(v => "<td>" + v + "</td>").join("") + "</tr>";
    }).join("") + "</tbody>";
  $("rotNet").textContent = [1,2,3,4].map(j => {
     const m = factorResults.rotations[j].quotas[geoRate].methods;
     return delta(m.factored.net-m[selector].net);
  }).join("  /  ");
}
let parents, checkpoints,
  cameraRate = 10;
function cameraStudy() {
  if (!parents || !checkpoints) return;
  for (const grid of document.querySelectorAll("#model-comparison table")) {
    const headers = Array.from(grid.tHead.rows[0].cells, (cell) => cell.textContent);
    for (const cell of grid.querySelectorAll("tbody td")) {
      cell.dataset.label = headers[cell.cellIndex];
    }
  }
  const picker = $("checkpoint");
  const labels = {
    base: t("Parent", "基座"),
    control: t("Full K", "全量内参"),
    xyz: t("XYZ · half K", "XYZ · 半量内参"),
    ray: t("Ray + depth · half K", "射线与深度 · 半量内参"),
  };
  const selected = picker.value || new URL(location.href).searchParams.get("checkpoint");
  const options = [];
  for (const size of ["4b", "9b"]) {
    for (const arm of Object.keys(labels)) {
      if (!checkpoints[size][arm]) continue;
      const sizeLabel = size === "9b" ? t("Spatial 9B", "空间 9B") : "4B";
      options.push(new Option(sizeLabel + " · " + labels[arm], size + "-" + arm));
    }
  }
  picker.replaceChildren(...options);
  picker.value = options.some((o) => o.value === selected) ? selected : "9b-base";
  const [size, arm] = picker.value.split("-");
  const q = checkpoints[size][arm],
    e = q.effect,
    r = q.routing[cameraRate];
  const start = q.no_k.passes,
    both = start - e.harms;
  const ci = e.ci95.map((x) => x.toFixed(2).replace("-", "−")).join(", ");
  const pp = (e.delta_pp > 0 ? "+" : "") + e.delta_pp.toFixed(2).replace("-", "−");
  $("modelEffect").textContent = t(
    "Without K, " + fmt(start) + " estimates pass. With K, " + fmt(q.with_k.passes) +
      " pass. The change is " + pp + " percentage points (95% CI [" + ci + "]).",
    "无内参时答对 " + fmt(start) + " 个，提供内参后答对 " + fmt(q.with_k.passes) +
      " 个。成功率变化为 " + pp + " 个百分点（95% 区间 [" + ci + "]）。",
  );
  const pairs = [
    [both, t("Correct both times", "两次均正确"), "both"],
    [e.rescues, t("Corrected by K", "加入 K 后纠正"), "rescued"],
    [e.harms, t("Lost after K", "加入 K 后由对变错"), "lost"],
    [e.n - e.rescues - e.harms - both, t("Missed both times", "两次均偏离目标"), "missed"],
  ];
  $("pairedStrip").innerHTML = pairs
    .map(([v, n, cls]) => '<div class="' + cls + '"><b>' + fmt(v) + "</b><span>" + n + "</span></div>")
    .join("");
  pressed("cameraRates", "rate", cameraRate);
  $("cameraVolume").textContent = t(
    "Supply K for " + r.k + " of " + fmt(e.n) + " scenes",
    "为 " + fmt(e.n) + " 个场景中的 " + r.k + " 个提供内参",
  );
  const m = Math.max(Math.abs(r.signed.net), Math.abs(r.difficulty.net), Math.abs(r.uniform), 1);
  const mixed = Math.min(r.signed.net, r.difficulty.net, r.uniform) < 0;
  $("cameraBars").classList.toggle("diverging", mixed);
  const signedWidth = (n) => ((mixed ? 50 : 100) * Math.abs(n)) / m;
  const style = (n, kind) => (n < 0 ? "negative" : n === 0 ? "zero" : kind);
  function bars(name, z, kind) {
    return bar(
      name,
      delta(z.net),
      signedWidth(z.net),
      style(z.net, kind),
      t(
        fmt(z.rescued) + " rescues − " + fmt(z.harmed) + " harms",
        fmt(z.rescued) + " 次纠正 − " + fmt(z.harmed) + " 次损失",
      ),
    );
  }
  $("cameraBars").innerHTML =
    bars(t("Signed gain", "预期净收益"), r.signed, "") +
    bars(t("Failure risk", "失败风险"), r.difficulty, "risk") +
    bar(
      t("Random", "随机排序"),
      (r.uniform > 0 ? "+" : "") + r.uniform.toFixed(Math.abs(r.uniform) < 0.1 ? 2 : 1),
      signedWidth(r.uniform),
      style(r.uniform, "random"),
      t("Expected net gain", "预期净增正确数"),
    );
  $("cameraTotal").textContent = fmt(start + r.signed.net) + " / " + fmt(e.n);
  $("cameraCount").textContent = t(
    "The first answers get " +
      start +
      " right. Risk ranking reaches " +
      fmt(start + r.difficulty.net) +
      " with the same " +
      r.k +
      " requests.",
    "首次回答正确 " +
      start +
      " 例。相同的 " +
      r.k +
      " 次请求下，风险排序达到 " +
      fmt(start + r.difficulty.net) +
      " 例。",
  );
  if (r.comparison) {
    const ci = r.comparison.ci95.map((x) => x.toFixed(2).replace("-", "−")).join(", ");
    const diff = delta(Number(r.comparison.pp.toFixed(2)));
    $("cameraInterval").textContent = t(
      "Gain vs. risk · " + diff + " pp, 95% CI [" + ci + "]",
      "收益排序相对风险排序 " + diff + " 个百分点，95% 区间 [" + ci + "]",
    );
  } else {
    $("cameraInterval").textContent = t(
      "Using K for every scene gives " + q.with_k.passes + " correct estimates.",
      "向全部场景提供内参时，共有 " + q.with_k.passes + " 个正确估计。",
    );
  }
  const cols = t(
    ["Parent", "Without K", "With K", "Rescues", "Harms", "General"],
    ["基座", "不提供 K", "提供 K", "纠正", "损失", "通用题"],
  );
  $("checkpointRows").innerHTML =
    "<thead><tr>" +
    cols.map((c) => '<th scope="col">' + c + "</th>").join("") +
    "</tr></thead><tbody>" +
    ["4b", "9b"]
      .map((k) => {
        const c = parents[k];
        return (
          '<tr><th scope="row">' +
          (k === "4b" ? "4B" : t("Spatial 9B", "空间 9B")) +
          "</th>" +
          [c.no_k.passes, c.with_k.passes, c.effect.rescues, c.effect.harms, c.general.passes]
            .map((n) => "<td>" + n + "</td>")
            .join("") +
          "</tr>"
        );
      })
      .join("") +
    "</tbody>";
}

let externalResults, physicalResults;
let filtered = new URL(location.href).searchParams.get("items")==="filtered";

function externalStudy() {
  if (!externalResults) return;
  const json = $("matchedSnapshot"), link=$("downloadExternal");
  if (json && !link.href.startsWith("blob:")) link.href=URL.createObjectURL(new Blob([json.textContent],{type:"application/json"}));
  const picker = $("panelModel");
  const id = picker.value || new URL(location.href).searchParams.get("panel");
  picker.replaceChildren(...Array.from($("checkpoint").options,o=>new Option(o.text,o.value)));
  picker.value = Array.from(picker.options).some(o=>o.value===id) ? id : "4b-control";
  const [key,arm] = picker.value.split("-");
  const row = externalResults.models[key][arm];
  const sections=["Size","Focal","Depth","Pose","Sim. motion","Real motion"];
  const fieldNames=t(["Size","Focal length","Depth","Camera pose","Simulated motion","Real motion"],["尺寸","焦距","深度","相机位姿","仿真运动","真实运动"]);
  $("physicalRows").innerHTML=sections.map((s,i)=>{
    const [v,n]=physicalResults[key][arm][s];
    return '<div><span>'+fieldNames[i]+'</span><b>'+v+' / '+n+'</b></div>';
  }).join("");
  const tasks = ["CV-Bench-local-all","BLINK-spatial5-val","ERQA-local-all","MMStar-local-all"];
  const fields = ["free","wrapped","choice"];
  const names = t(["Strict","Format","Option scores"],["严格单字母","格式复算","候选项打分"]);
  const field = (x) => (filtered?"complete_":"")+x;
  const cell = (q,metric) => (100*q[field(metric)]/q[field("n")]).toFixed(2);
  $("panelMeans").innerHTML=fields.map((m,i)=>'<div class="series-'+i+'"><span>'+names[i]+'</span><strong>'+row.means[field(m)].toFixed(2)+'%</strong></div>').join("");
  $("panelDetails").innerHTML=tasks.map((name,i)=>{
    const q=row.tasks[name];
    return '<div class="benchmark"><h3>'+["CV-Bench","BLINK","ERQA","MMStar"][i]+'</h3><small>'+fmt(q[field("n")])+t(' items',' 题')+'</small>'+fields.map((m,j)=>{
      const v=cell(q,m);
      return '<div class="entry series-'+j+'"><span>'+names[j]+'</span><div class="strip"><i style="width:'+v+'%"></i></div><b>'+v+'%</b></div>';
    }).join("")+'</div>';
  }).join("");
  const sum = (k)=>tasks.reduce((s,n)=>s+row.tasks[n][field(k)],0);
  const ties=fmt(tasks.reduce((v,b)=>v+row.tasks[b].tie,0));
  const uniform=row.means.uniform_choice.toFixed(2);
  $("tieStats").textContent=t("On the full set, "+ties+" items have tied highest scores. Selecting the first listed maximum gives "+row.means.choice.toFixed(2)+"%. Splitting credit uniformly gives "+uniform+"%.",
    "全量题集中有 "+ties+" 道题的最高分并列。按选项顺序选第一项为 "+row.means.choice.toFixed(2)+"%，按并列项均分计分为 "+uniform+"%。");
  const hits=fields.map(sum).map(fmt);
  $("panelCounts").textContent=t("Out of "+fmt(sum("n"))+" questions, "+hits[0]+" were correct under strict scoring, "+hits[1]+" with format rescoring and "+hits[2]+" by option score.",
    "按题目计数，共 "+fmt(sum("n"))+" 题。严格单字母答对 "+hits[0]+" 题，格式复算答对 "+hits[1]+" 题，候选项打分答对 "+hits[2]+" 题。");
  const bad = fmt(sum("invalid")), badFormat = fmt(sum("wrapped_invalid"));
  $("panelCounts").textContent+=t(" Strict scoring rejects "+bad+" responses and format rescoring rejects "+badFormat+". The option comparison always chooses a listed letter.",
    " 严格规则判为无效的回答有 "+bad+" 条，格式复算后有 "+badFormat+" 条。候选项打分每题都选出一个题内字母。");
  if (location.protocol!=="file:") {
    const url = new URL(location.href);
    if(filtered) url.searchParams.set("items","filtered");
    else url.searchParams.delete("items");
    history.replaceState({}, "", url);
  }
  $("allItems").setAttribute("aria-pressed",String(!filtered));
  $("clearItems").setAttribute("aria-pressed",String(filtered));
}
$("panelModel").onchange=()=>{
  if(location.protocol!=="file:"){
    const url=new URL(location.href);
    url.searchParams.set("panel",$("panelModel").value);
    history.replaceState({}, "", url);
  }
  externalStudy();
};
$("allItems").onclick=()=>{filtered=false;externalStudy()};
$("clearItems").onclick=()=>{filtered=true;externalStudy()};

let trainingStudy, alignedPrompt = true;
function trainingResults() {
  if (!trainingStudy) return;
  const roster = trainingStudy.multiple_choice;
  const mode = alignedPrompt ? "current" : "original";
  const x = roster.cells["control-"+mode], y = roster.cells["format-"+mode];
  const dif = roster.full.contrasts["training_"+mode];
  const percent = z => z.toFixed(2) + "%";
  const plus = z => (z>0?"+":"") + z.toFixed(2);
  const ci = a => "[" + a.ci95.map(q=>q.toFixed(2)).join(", ") + "]";
  const str = (obj, field) => Object.values(obj.tasks).reduce((sum,u)=>sum+u[field],0);
  const columns=t(["Strict","Format","Option"],["严格分","格式复算","候选项分"]);
  $("originalTest").setAttribute("aria-pressed",String(!alignedPrompt));
  $("alignedTest").setAttribute("aria-pressed",String(alignedPrompt));
  $("letterDelta").innerHTML = ["strict","wrapped","choice"].map((field,i)=>{
    const v=dif[field];
    return "<div><span>"+columns[i]+"</span><strong>"+percent(x.means[field])+" → "+percent(y.means[field])+
      "</strong><small>"+plus(v.pp)+t(" pp "," 个百分点 ")+ci(v)+"</small></div>";
  }).join("");
  $("letterCompare").innerHTML = [x,y].map((item,i)=>{
    const hits=str(item,"passes"), valid=5180-str(item,"invalid");
    return '<div><b>'+t(["Prefixed target","Letter target"],["带前缀训练","单字母训练"])[i]+
     '</b><code>'+(i===0?"Answer: B":"B")+'</code><span>'+fmt(valid)+t(" valid · "," 个格式合规 · ")+fmt(hits)+
     t(" correct"," 个答对")+'</span><div class="format-line"><i style="width:'+(100*valid/5180)+'%"></i></div></div>';
  }).join("");
  const benches=["CV-Bench-local-all","BLINK-spatial5-val","ERQA-local-all","MMStar-local-all"];
  const tab=(h,rows)=>'<thead><tr>'+h.map(u=>'<th scope="col">'+u+'</th>').join('')+
    '</tr></thead><tbody>'+rows.map(row=>'<tr><th scope="row">'+row[0]+'</th>'+row.slice(1).map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')+'</tbody>';
  $("letterTasks").innerHTML='<table>'+tab(t(["Strict","Prefix","Letter"],["严格分","前缀组","字母组"]),
    benches.map((b,i)=>[["CV-Bench","BLINK","ERQA","MMStar"][i],percent(x.tasks[b].pct),percent(y.tasks[b].pct)]))+'</table>';
  $("letterInfo").textContent=t("Counts pool 5,180 responses. Brackets give 95% paired intervals across image groups. The earlier aligned pass scored 2.84% on the original weights. The matched rerun scores 2.74%.",
    "计数汇总 5,180 份回答。括号内为按图像分组的配对 95% 区间。原权重在统一题面上的历史严格分为 2.84%，同轮复跑为 2.74%。");
  const locations=trainingStudy.locations;
  $("letterInternal").innerHTML=tab(t(["Task","Prefix","Letter","Difference (pp)"],["任务","前缀组","字母组","差值（百分点）"]),
   ["with_k","no_k","paired","general"].map((key,i)=>[t(["With K","Without K","Both conditions","General"],["提供内参","隐藏内参","两种条件合计","通用题"])[i],
     ...["control","format"].map(v=>fmt(locations[v].metrics[key].passes)+" / "+fmt(locations[v].metrics[key].n)),plus(locations.contrast[key].delta_pp)]));
  const type=n=>zh?n.replace("Size","尺寸").replace("Depth","深度").replace("Rotation","旋转").replace("Distance","距离"):n;
  $("transitionRows").innerHTML=tab(t(["Case","Measure","Limit","First","Second","Third"],["编号","指标","阈值","首轮","次轮","第三轮"]),
   trainingStudy.flips.map(r=>[r.case,type(r.criterion),r.threshold+r.unit,r.first.toFixed(3),r.second.toFixed(3),r.replay?t("Pass","通过"):t("Fail","失分")]));
}

function redraw() {
  document.documentElement.lang = zh ? "zh-Hans" : "en";
  document.title = t(
    "Kairos · Signed Gains for Selective Replanning and 3D Localization",
    "Kairos · 选择性重规划与三维定位的净收益",
  );
  $("language").textContent = t("中文", "EN");
  $("language").lang = t("zh-Hans", "en");
  for (const node of langNodes) node.textContent = zh ? node.dataset.zh : node.dataset.en;
  showClip();
  if (data) {
    control();
    bound();
    locationChart();
    cameraStudy();
    externalStudy();
    trainingResults();
  }
}
$("language").onclick = () => {
  zh = !zh;
  try {
    localStorage.setItem("kairos-lang", zh ? "zh" : "en");
  } catch {}
  if (location.protocol !== "file:") {
    const url = new URL(location.href);
    url.searchParams.set("lang", zh ? "zh" : "en");
    history.replaceState({}, "", url);
  }
  redraw();
};
$("copy").onclick = async () => {
  try {
    await navigator.clipboard.writeText($("commands").textContent);
    $("copy").textContent = t("Copied", "已复制");
  } catch {
    const range = document.createRange();
    range.selectNodeContents($("commands"));
    const sel = window.getSelection();
    sel.removeAllRanges();
    sel.addRange(range);
    $("copy").textContent = t("Selected", "已选中");
  }
  setTimeout(() => ($("copy").textContent = t("Copy commands", "复制命令")), 1900);
};
async function start() {
  redraw();
  const embedded = $("snapshot");
  if (embedded) {
    data = JSON.parse(embedded.textContent);
    $("download").href = URL.createObjectURL(
      new Blob([embedded.textContent], { type: "application/json" }),
    );
  } else {
    const response = await fetch("data/summary.json");
    if (!response.ok) throw new Error("Results file unavailable");
    data = await response.json();
  }
  for (const b of $("suites").querySelectorAll("button"))
    b.onclick = () => {
      suite = b.dataset.suite;
      control();
    };
  rateButtons("controlRates", (p) => {
    controlRate = p;
    control();
  });
  rateButtons("geoRates", (p) => {
    geoRate = p;
    locationChart();
  });
  const parentData = $("parentSnapshot");
  parents = parentData
    ? JSON.parse(parentData.textContent)
    : await fetch("data/parents.json").then((response) => response.json());
  const matched = $("matchedSnapshot");
  const results = matched
    ? JSON.parse(matched.textContent)
    : await fetch("data/comparison.json").then((response) => response.json());
  trainingStudy=results.training_format;
  $("alignedTest").onclick=()=>{alignedPrompt=true;trainingResults();};
  $("originalTest").onclick=()=>{alignedPrompt=false;trainingResults();};
  callsByWindow=results.window_pool;
  intervalsByWindow=results.window_intervals;
  factorResults = results.factored;
  $("rankChoice").onchange = () => {
    selector = $("rankChoice").value;
    locationChart();
  };
  physicalResults = results.spatial_counts;
  externalResults = results.external;
  checkpoints = results.checkpoints;
  $("checkpoint").onchange = () => {
    if (location.protocol !== "file:") {
      const url = new URL(location.href);
      url.searchParams.set("checkpoint", $("checkpoint").value);
      history.replaceState({}, "", url);
    }
    cameraStudy();
  };
  rateButtons("cameraRates", (p) => {
    cameraRate = p;
    cameraStudy();
  });
  $("requests").max = data.room.eligible;
  $("requests").oninput = bound;
  redraw();
}
start().catch(() => {
  $("controlFoot").textContent = t(
    "Open the hosted project page or serve docs/ over HTTP to load the results.",
    "请在项目网站上查看结果，或使用 HTTP 服务打开 docs/。",
  );
});
