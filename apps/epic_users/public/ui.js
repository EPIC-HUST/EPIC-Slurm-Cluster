"use strict";

const $ = id => document.getElementById(id);
const escapeHtml = value => String(value ?? "").replace(/[&<>"']/g, c => (
  {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
const icon = name => `<svg aria-hidden="true"><use href="#${name}"/></svg>`;
const short = host => host.replace(/^epic-cluster-compute-/, "").toUpperCase();
const roles = {"user": "普通用户", "epic-operators": "业务管理员", "epic-superadmins": "超级管理员"};
const statuses = {all: "全部用户", active: "正常", expiring: "即将到期", expired: "已到期", disabled: "已停用"};
const actions = {add: "新增用户", edit: "编辑授权", disable: "停用用户", enable: "恢复用户", renew: "调整有效期",
  apply: "部署清单", defer: "更新延后节点", "web-check": "提交网页检查", "web-apply": "提交网页部署",
  init: "首次导入", migrate: "清单迁移", expire: "到期回收", "ood-passwd": "设置 OOD 密码",
  "ood-passwd-failed": "设置密码失败", "apply-failed": "部署失败", "check-failed": "检查失败"};
const labels = {uid: "UID", name: "用户名", groups: "用户组", slurm_account: "记账账户", access: "节点授权",
  disabled: "人工停用", expires_at: "截止日", created_at: "创建日期", pending: "延后任务", revision: "清单版本",
  freeze: "到期回收", thaw: "恢复授权", user: "用户", shell: "Shell", home: "主目录", gid: "GID"};
const size = 12;
let state, page = 1, filter = "all", view = "directory", busy = false, toastTimer;
let editing, deferred = new Set();
let preview, pollTimer, submitting = false, deployError = "";

function toast(message) {
  clearTimeout(toastTimer);
  $("toast").textContent = message;
  $("toast").hidden = false;
  toastTimer = setTimeout(() => { $("toast").hidden = true; }, 4200);
}

async function request(body, route = body ? "save" : "state") {
  const response = await fetch("?" + route, {
    method: body ? "POST" : "GET", cache: "no-store", mode: "same-origin",
    headers: body ? {"Content-Type": "application/json", "X-Epic-User": "registry"} : {},
    body: body ? JSON.stringify(body) : undefined
  });
  const payload = await response.json().catch(() => { throw Error("请检查 OOD 登录状态和应用配置。"); });
  if (!response.ok) throw Error(payload.error || "请求失败，请重新登录。");
  return payload;
}

function options(values, chosen, first) {
  const pairs = values.map(v => Array.isArray(v) ? v : [v, v]);
  if (first) pairs.unshift(["", first]);
  return pairs.map(([value, label]) => `<option value="${escapeHtml(value)}" ${value === chosen ? "selected" : ""}>${escapeHtml(label)}</option>`).join("");
}

function roleBadge(role) {
  if (!Object.hasOwn(roles, role)) return "";
  return `<span class="role ${role}">${roles[role]}</span>`;
}

function nameplate(name, subtitle, uid = 0, draft = false, role = null) {
  return `<span class="avatar c${uid % 5}">${escapeHtml(name.slice(0, 2).toUpperCase())}</span>
    <span>${escapeHtml(name)}${draft ? '<span class="draft" title="有待部署修改" aria-label="有待部署修改"></span>' : ""}
    <small>${escapeHtml(subtitle)}${roleBadge(role)}</small></span>`;
}

async function load() {
  $("refresh").disabled = $("add").disabled = true;
  $("error").hidden = true;
  try {
    const data = await request();
    state = data;
    preview = null;
    deployError = "";
    clearTimeout(pollTimer);
    if (state.job.status === "running") pollTimer = setTimeout(pollJob, 2500);
    state.users.sort((a, b) => a.uid - b.uid);
    $("identity").innerHTML = `<div class="person">${nameplate(state.actor, roles[state.role])}</div>`;
    for (const [id, values, label] of [
      ["roleFilter", Object.entries(roles), "全部身份"],
      ["group", state.groups, "全部用户组"], ["account", state.accounts, "全部记账账户"],
      ["host", state.hosts.map(h => [h, short(h)]), "全部节点"],
      ["right", [["ssh", "SSH 直连"], ["slurm", "Slurm 提交"]], "全部权限"]
    ]) $(id).innerHTML = options(values, $(id).value, label);
    $("add").disabled = false;
    deferred = new Set(state.deferred);
    render();
  } catch (err) {
    state = null;
    $("error").textContent = err.message;
    $("error").hidden = false;
    $("meta").textContent = "未能读取清单，请刷新重试。";
    for (const section of document.querySelectorAll("main section")) section.hidden = true;
  } finally {
    $("refresh").disabled = false;
  }
}

function render() {
  if (!state) return;
  for (const button of document.querySelectorAll("[data-view]")) {
    if (button.dataset.view === view) button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
    $(button.dataset.view).hidden = button.dataset.view !== view;
  }
  $("title").textContent = {directory: "User Management", pending: "Pending Changes", history: "Activity Log"}[view];
  $("meta").innerHTML = view === "history" ? "最近 100 条记录 · 北京时间" :
    `清单 <b>v${state.revision}</b>　·　${state.applied ? "已部署 v" + state.applied : "尚未部署"}`;
  $("add").hidden = view !== "directory";
  const count = Object.keys(state.changes).length;
  $("count").textContent = count || (pendingTasks().length ? "!" : "");
  if (view === "directory") directory();
  if (view === "pending") pending();
  if (view === "history") historyList();
}

function category(user) {
  return user.status === "permanent" ? "active" : user.status;
}

function statusBadge(user) {
  return `<span class="state ${category(user)}">${statuses[category(user)]}</span><small>${escapeHtml(user.expires_at || "永久有效")}</small>`;
}

function grants(user, host) {
  if (["expired", "disabled"].includes(user.status)) return '<span class="muted">—</span>';
  return (user.access[host] || []).map(r => `<span class="grant ${r}">${r === "ssh" ? "SSH" : "Slurm"}</span>`).join("") || '<span class="muted">—</span>';
}

function directory() {
  const q = $("query").value.trim().toLowerCase();
  const role = $("roleFilter").value;
  const [group, account, host, right] = ["group", "account", "host", "right"].map(id => $(id).value);
  const matches = state.users.filter(u => {
    if (!u.name.includes(q) && !String(u.uid).includes(q)) return false;
    if (role && u.role !== role) return false;
    if (group && !u.groups.includes(group) || account && account !== u.slurm_account) return false;
    if (!host && !right) return true;
    if (["expired", "disabled"].includes(u.status)) return false;
    return (host ? [host] : state.hosts).some(h => right ? u.access[h]?.includes(right) : u.access[h]?.length);
  });
  const subset = key => key === "all" ? matches : matches.filter(u => category(u) === key);
  $("statuses").innerHTML = Object.entries(statuses).map(([key, label]) =>
    `<button data-filter="${key}" aria-pressed="${filter === key}" ${key === "expiring" ? 'title="未来 30 天内到期"' : ""}>${label}<span>${subset(key).length}</span></button>`).join("");
  const users = subset(filter);
  const pages = Math.max(1, Math.ceil(users.length / size));
  page = Math.min(pages, Math.max(1, page));
  const start = (page - 1) * size;
  $("columns").innerHTML = `<tr><th>用户 / UID / 身份</th><th>用户组</th><th>Slurm 账户</th>
    ${state.hosts.map(h => `<th class="machine" title="${escapeHtml(h)}">${escapeHtml(short(h))}</th>`).join("")}
    <th>状态 / 截止日</th><th></th></tr>`;
  $("rows").innerHTML = users.slice(start, start + size).map(u =>
    `<tr data-name="${escapeHtml(u.name)}"><td><button class="person">
     ${nameplate(u.name, "UID " + u.uid, u.uid, Object.hasOwn(state.changes, u.name), u.role)}
     </button></td><td>${u.groups.map(g => `<span class="tag">${escapeHtml(g)}</span>`).join("") || "—"}</td>
     <td>${escapeHtml(u.slurm_account)}</td>${state.hosts.map(h => `<td class="machine">${grants(u, h)}</td>`).join("")}
     <td>${statusBadge(u)}</td><td>${icon("next")}</td></tr>`).join("");
  $("empty").hidden = users.length !== 0;
  $("range").textContent = users.length ? `显示 ${start + 1} – ${Math.min(start + size, users.length)}，共 ${users.length} 人` : "共 0 人";
  $("pages").textContent = `${page} / ${pages}`;
  $("prev").disabled = page <= 1;
  $("nextPage").disabled = page >= pages;
}

function valueText(key, value) {
  if (value == null) return key === "expires_at" ? "永久有效" : "—";
  if (typeof value === "boolean") return value ? "是" : "否";
  if (Array.isArray(value)) return value.join("、") || "无";
  if (key === "access") return Object.entries(value).map(([host, rights]) =>
    `${short(host)} (${rights.join(" + ")})`).join("，") || "无";
  return typeof value === "object" ? JSON.stringify(value) : String(value);
}

function detailsFor(fields) {
  return `<div class="diff">${Object.entries(fields).map(([k, v]) => {
    const pair = v && typeof v === "object" && Object.hasOwn(v, "before");
    const before = pair ? `<del>${escapeHtml(valueText(k, v.before))}</del> → ` : "";
    return `<p><b>${escapeHtml(labels[k] || k)}</b>${before}<ins>${escapeHtml(valueText(k, pair ? v.after : v))}</ins></p>`;
  }).join("")}</div>`;
}

function pendingTasks() {
  const lines = [];
  for (const [task, hosts] of Object.entries(state.pending)) {
    for (const [host, names] of Object.entries(hosts)) {
      if (names.length) lines.push(`${short(host)} 仍有 ${names.length} 人的 ${{identity: "账户", ssh: "SSH", quota: "配额"}[task] || task} 任务延后。`);
    }
  }
  if (state.retry.length) lines.push("有未完成的部署或到期回收，请核对计划中的重试范围。");
  const due = state.users.filter(u => u.status === "expired" && !state.frozen.includes(u.name));
  if (due.length) lines.push(`清单中已到期、尚未回收的用户有 ${due.map(u => u.name).join("、")}。`);
  return lines;
}

function resuming() {
  return state.deferred.filter(host => !deferred.has(host));
}

function commands() {
  const flags = [...deferred].map(host => ` --defer ${host}`).join("") +
    resuming().map(host => ` --resume ${host}`).join("");
  const steps = [["预览计划", "plan"], ["检查部署", "check"], ["执行部署", `apply --revision ${state.revision}`]];
  $("commands").innerHTML = steps.map(([label, cmd], index) =>
    `<div class="row"><strong>${index + 1}. ${label}</strong>
    <button class="plain" data-copy="step${index}" aria-label="复制${label}命令">${icon("copy")}复制</button></div>
    <pre id="step${index}">${escapeHtml("sudo epic-user " + cmd + flags)}</pre>`).join("");
}

function scopeDetails(work) {
  const rows = [];
  function add(label, names) {
    if (names?.length) rows.push(`<details><summary>${escapeHtml(label)} · ${names.length} 人</summary>
      <p class="muted">${escapeHtml(names.join("、"))}</p></details>`);
  }
  for (const [key, title] of [["identity", "账户"], ["ssh", "SSH"], ["quota", "配额"]]) {
    for (const [host, names] of Object.entries(work[key])) add(`${short(host)} · ${title}`, names);
    for (const [host, names] of Object.entries(work.pending[key])) add(`延后 ${short(host)} · ${title}`, names);
  }
  add("仅从控制节点读取公钥", work.ssh_key_source_users);
  add("OOD 远程文件", work.ood_remote_users);
  add("Slurm 授权", work.slurm_users);
  add("到期回收", work.freeze);
  add("恢复提交", work.thaw);
  if (work.deferred_hosts.length || work.deferral_changed) {
    rows.unshift(`<p>部署后保持延后 · ${escapeHtml(work.deferred_hosts.map(short).join("、") || "无")}</p>`);
  }
  if (resuming().length) rows.unshift(`<p>恢复同步 · ${escapeHtml(resuming().map(short).join("、"))}</p>`);
  if (work.freeze.length) rows.unshift('<p class="error">到期回收将移除 OOD 密码并取消这些用户的排队作业。</p>');
  if (!work.runnable) rows.push('<p class="muted">所选范围内没有需要执行的任务。</p>');
  return `<div class="scope"><p><strong>执行范围</strong> · 展开查看用户</p>${rows.join("")}</div>`;
}

function renderDeployment() {
  if (!state || view !== "pending" || !$("deployment")) return;
  const job = state.job;
  const running = job.status === "running";
  const locked = submitting || running;
  const passed = preview?.runnable && job.stage === "check" && job.status === "success" &&
    job.plan_id === preview.plan_id && job.actor === state.actor && state.revision === job.revision;
  $("deferHosts").disabled = locked;
  const statusText = {running: "进行中", success: "成功", failed: "失败", interrupted: "已中断"};
  let message = "";
  if (job.id) {
    const failed = ["failed", "interrupted"].includes(job.status);
    const stamp = new Date(job.started).toLocaleString("zh-CN", {timeZone: "Asia/Shanghai"});
    message = `<div class="job ${escapeHtml(job.status)}">
      <strong>v${job.revision} · ${job.stage === "apply" ? "部署" : "检查"}${statusText[job.status]}</strong>
      <div>${escapeHtml(job.actor)} · ${escapeHtml(stamp)}</div>
      ${job.defer.length ? `<div>延后 ${escapeHtml(job.defer.map(short).join("、"))}</div>` : ""}
      ${job.resume?.length ? `<div>恢复同步 ${escapeHtml(job.resume.map(short).join("、"))}</div>` : ""}
      ${running ? "后台任务运行中，关闭页面不会取消任务。" : ""}
      ${failed ? `<div>请核对计划并重新检查。排障日志单元为 epic-user-web-${escapeHtml(job.id)}.service</div>` : ""}
      ${job.stage === "check" && job.status === "success" && !passed ? "<div>请预览当前范围，只有本人通过检查的相同计划可以部署。</div>" : ""}
    </div>`;
  }
  $("deployment").innerHTML = `${message}${preview ? scopeDetails(preview) : ""}
    ${deployError ? `<p class="error">${escapeHtml(deployError)}</p>` : ""}
    <div class="actions">
      <button data-stage="plan" ${locked ? "disabled" : ""}>预览计划</button>
      <button data-stage="check" ${locked || !preview?.runnable ? "disabled" : ""}>检查</button>
      <button data-stage="apply" class="primary" ${locked || !passed ? "disabled" : ""}>部署变更</button>
    </div>`;
}

async function submitStage(stage) {
  if (submitting || state.job.status === "running") return;
  const revision = state.revision;
  if (stage === "apply") {
    const later = deferred.size ? `\n延后节点：${[...deferred].map(short).join("、")}` : "";
    const warning = preview.freeze.length ? `\n将回收到期权限并取消排队作业：${preview.freeze.join("、")}` : "";
    const resume = resuming().length ? `\n恢复同步：${resuming().map(short).join("、")}` : "";
    if (!window.confirm(`确认在集群部署清单 v${revision}？\n这会执行所有已检查的变更和重试任务。${later}${resume}${warning}`)) return;
  }
  submitting = true;
  deployError = "";
  renderDeployment();
  try {
    const result = await request({stage, revision, defer: [...deferred], resume: resuming(),
      plan_id: stage === "plan" ? null : preview.plan_id}, "deploy");
    if (stage === "plan") {
      if (result.deferred_hosts.length !== deferred.size || result.deferred_hosts.some(h => !deferred.has(h))) {
        throw new Error("延后节点已变化，请刷新后重新核对。");
      }
      preview = result;
    } else {
      state.job = result;
      clearTimeout(pollTimer);
      pollTimer = setTimeout(pollJob, 2000);
    }
  } catch (err) {
    deployError = err.message;
    preview = null;
  } finally {
    submitting = false;
    renderDeployment();
  }
}

async function pollJob() {
  if (state?.job.status !== "running") return;
  try {
    const job = await request(null, "job");
    if (!state) return;
    state.job = job;
    deployError = "";
    if (job.status !== "running") {
      if (job.stage === "apply" && !$("drawer").open) await load();
      else renderDeployment();
      return;
    }
  } catch {
    deployError = "暂时无法获取后台状态，正在自动重试。请勿重复提交。";
  }
  renderDeployment();
  pollTimer = setTimeout(pollJob, 3500);
}

function pending() {
  const items = Object.entries(state.changes);
  const userRoles = new Map(state.users.map(u => [u.name, u.role]));
  const notes = pendingTasks();
  $("pending").innerHTML = `<div>
    ${notes.length ? `<div class="note">${notes.map(escapeHtml).join("<br>")}</div>` : ""}
    <div class="panel">${items.map(([name, change]) => `<details open><summary class="event">
    <strong>${escapeHtml(name)}</strong>${roleBadge(userRoles.get(name))}<span class="mark">${change.add ? "新增" : "修改"}</span>${icon("next")}</summary>
    ${detailsFor(change.add || change)}</details>`).join("") || '<div class="empty">清单与已部署的用户配置一致。</div>'}</div></div>
    <div class="panel content"><h3>增量部署 · v${state.revision}</h3>
    <div class="note">部署包含所有管理员已保存的变更及重试任务。检查通过后仍需确认部署。</div>
    <fieldset id="deferHosts"><legend>延后离线节点（可选）</legend><div class="checks">
    ${state.hosts.map(h => check("defer", h, short(h), deferred.has(h))).join("")}</div></fieldset>
    <p class="muted">延后会持续生效，只影响计算节点本地任务。节点上线后，取消勾选并部署即可补齐积压任务。</p>
    <div id="deployment" aria-live="polite"></div>
    <details class="terminal"><summary>查看终端命令</summary><div id="commands"></div></details></div>`;
  commands();
  renderDeployment();
}

function historyList() {
  $("history").innerHTML = state.history.map(entry => {
    const {action, time, actor, before, after, ...other} = entry;
    const fields = {...other};
    for (const [key, val] of Object.entries(after || {})) {
      if (!before) fields[key] = val;
      else if (JSON.stringify(before[key]) !== JSON.stringify(val)) fields[key] = {before: before[key], after: val};
    }
    const stamp = new Date(time).toLocaleString("sv-SE", {timeZone: "Asia/Shanghai"});
    return `<details><summary class="event"><time>${escapeHtml(stamp)}</time>
      <strong>${escapeHtml(actor)}</strong><span class="tag">${escapeHtml(actions[action] || action)}</span>
      ${escapeHtml(after?.name || entry.user || "")}${icon("next")}</summary>${detailsFor(fields)}</details>`;
  }).join("") || '<div class="empty">暂无操作记录。</div>';
}

function check(name, value, label, checked) {
  return `<label class="check"><input type="checkbox" name="${escapeHtml(name)}" value="${escapeHtml(value)}"
    ${checked ? "checked" : ""}>${escapeHtml(label)}</label>`;
}

function accessFields(user, readonly) {
  return `<fieldset ${readonly ? "disabled" : ""}>
    <label class="field">Slurm 记账账户<select name="account" required>
      ${options(state.accounts, user?.slurm_account, "请选择账户")}</select></label>
    <fieldset><legend>Linux 用户组</legend><div class="checks">
      ${state.groups.map(g => check("groups", g, g, user?.groups.includes(g))).join("")}
    </div></fieldset>
    <h3>计算节点授权</h3>
    <div class="matrix"><table><thead><tr><th>计算节点</th><th class="machine">SSH 直连</th><th class="machine">Slurm 提交</th></tr></thead>
    <tbody>${state.hosts.map(h => `<tr><td title="${escapeHtml(h)}">${escapeHtml(short(h))}</td>
      ${["ssh", "slurm"].map(r => `<td><label class="check"><input type="checkbox" name="host:${escapeHtml(h)}" value="${r}"
      aria-label="${escapeHtml(short(h))} ${r}" ${user?.access[h]?.includes(r) ? "checked" : ""}></label></td>`).join("")}</tr>`).join("")}
    </tbody></table></div>
    <small>两项授权独立。取消勾选会撤销对应授权。记账账户和用户组不会自动授予节点权限。</small>
  </fieldset>`;
}

function validityFields(renew) {
  return `<div class="pair"><label class="field">有效期
    <select id="mode" name="mode">${options([["permanent", "永久有效"], ["days", renew ? "延长天数" : "按天设置"], ["date", "指定截止日"]], renew ? "days" : "permanent")}</select></label>
    <label class="field" id="days">天数<input type="number" name="days" min="1" max="36500" value="90" required></label>
    <label class="field" id="date">截止日<input type="date" name="date" required min="${state.today}"></label>
    </div><div class="note">截止日为北京时间首个不可用日。${renew ? "按天续期从原截止日和今天中较晚的一天起算。续期不会解除人工停用。" : "到期后将回收登录和作业提交权限。"}</div>`;
}

function updateValidity() {
  for (const key of ["days", "date"]) {
    const hidden = $("mode").value !== key;
    $(key).hidden = hidden;
    $(key).querySelector("input").disabled = hidden;
  }
}

function openEditor(action, user) {
  const locked = action === "edit" && !user.can_edit;
  editing = {action, user, revision: state.revision, dirty: false};
  $("drawerTitle").textContent = action === "edit" && locked ? "用户详情" : actions[action];
  $("formError").hidden = true;
  let fields = user ? `<div class="profile row"><div class="person">${nameplate(user.name, "UID " + user.uid + " · " + user.home, user.uid, false, user.role)}</div>
    <div>${statusBadge(user)}</div></div>` : "";
  let buttons = '<button type="button" data-close>取消</button>';
  let submit = "保存到清单";
  if (action === "add") {
    fields += `<div class="pair">
      <label class="field">用户名<input name="name" autocomplete="off" required maxlength="32" placeholder="例如 visitor" pattern="[a-z_][a-z0-9_\\-]{0,31}"></label>
      <label class="field">UID<input type="number" name="uid" required min="10000" max="19999" placeholder="10000 – 19999"></label></div>`;
  }
  if (action === "edit") {
    if (locked) submit = "";
    if (user.protected) {
      if (locked) {
        fields += '<div class="note">仅超级管理员可以修改管理员的资源权限。</div>';
        buttons = '<button type="button" data-close>关闭</button>';
      } else {
        $("drawerTitle").textContent = "编辑资源权限";
        fields += '<div class="note">可修改记账账户、用户组和节点授权。管理员身份由 administrators.yml 维护，账户永久有效。</div>';
      }
    } else {
      const toggle = user.disabled ? "enable" : "disable";
      buttons = `<button type="button" class="${user.disabled ? "" : "warn"}" data-action="${toggle}">${actions[toggle]}</button>
        <button type="button" data-action="renew">调整有效期</button>`;
      if (user.disabled) fields += '<div class="note">当前已停用，以下是保留的授权配置。恢复后才能编辑。</div>';
    }
  }
  if (action === "edit" || action === "add") fields += accessFields(user, locked);
  if (action === "add" || action === "renew") fields += validityFields(action === "renew");
  if (action === "enable" || action === "disable") {
    fields += action === "disable" ?
      '<div class="error">部署后将禁止登录、撤销节点和分区授权并移除 OOD 密码。保留 UID 和用户文件，已有会话和作业需另行处理。</div>' :
      '<div class="note">恢复不会延长有效期。已过期的用户还需续期，部署后请在终端重新设置 OOD 密码。</div>';
    submit = action === "disable" ? "确认停用" : "确认恢复";
  }
  if (submit) {
    fields += `<small>当前清单 v${state.revision} · 保存后需在控制节点部署才会生效。</small>`;
    buttons += `<button type="submit" class="${action === "disable" ? "danger" : "primary"}">${submit}</button>`;
  }
  $("fields").innerHTML = fields;
  $("buttons").innerHTML = buttons;
  if ($("mode")) {
    $("mode").onchange = updateValidity;
    updateValidity();
  }
  if (!$("drawer").open) $("drawer").showModal();
  $("fields").scrollTop = 0;
  $("fields").querySelector('input[name="name"], #mode')?.focus();
}

function formPayload() {
  const {action, user, revision} = editing;
  const values = new FormData($("editor"));
  const body = {action, revision, name: user?.name || values.get("name")};
  if (action === "add") body.uid = Number(values.get("uid"));
  if (action === "add" || action === "edit") {
    body.account = values.get("account");
    body.groups = values.getAll("groups");
    body.access = Object.fromEntries(state.hosts.map(h => [h, values.getAll("host:" + h)]));
  }
  if (action === "add" || action === "renew") {
    body.validity = {permanent: "permanent", days: Number(values.get("days")), date: values.get("date")}[values.get("mode")];
  }
  return body;
}

$("editor").onsubmit = async event => {
  event.preventDefault();
  if (busy || !$("buttons").querySelector('[type="submit"]')) return;
  const body = formPayload();
  busy = true;
  $("formError").hidden = true;
  const buttons = $("editor").querySelectorAll("button");
  buttons.forEach(b => { b.disabled = true; });
  $("fields").inert = true;
  try {
    await request(body);
    $("drawer").close();
    toast(`${body.name} 已保存到清单，请在「待部署」核对变更。`);
    await load();
  } catch (err) {
    $("formError").textContent = err.message;
    $("formError").hidden = false;
  } finally {
    busy = false;
    $("fields").inert = false;
    buttons.forEach(b => { b.disabled = false; });
  }
};

$("editor").oninput = () => { editing.dirty = true; };
function mayDiscard() {
  return !busy && (!editing.dirty || window.confirm("尚有未保存的修改，确定放弃吗？"));
}
$("drawer").oncancel = event => { if (!mayDiscard()) event.preventDefault(); };
$("drawer").onclick = event => {
  if (busy) return;
  if (event.target.closest("[data-close]") && mayDiscard()) $("drawer").close();
  const next = event.target.closest("[data-action]");
  if (next && mayDiscard()) openEditor(next.dataset.action, editing.user);
};
$("rows").onclick = event => {
  const row = event.target.closest("[data-name]");
  if (row) openEditor("edit", state.users.find(u => u.name === row.dataset.name));
};
$("statuses").onclick = event => {
  const tab = event.target.closest("[data-filter]");
  if (tab) { filter = tab.dataset.filter; page = 1; directory(); }
};
document.querySelector("nav").onclick = event => {
  const button = event.target.closest("button");
  if (button) { view = button.dataset.view; render(); }
};
$("pending").onchange = event => {
  const item = event.target;
  if (item.name === "defer") {
    if (item.checked) deferred.add(item.value);
    else deferred.delete(item.value);
    commands();
    preview = null;
    deployError = "";
    renderDeployment();
  }
};
$("pending").onclick = async event => {
  const stage = event.target.closest("[data-stage]");
  if (stage) return submitStage(stage.dataset.stage);
  const button = event.target.closest("[data-copy]");
  if (!button) return;
  try {
    await navigator.clipboard.writeText($(button.dataset.copy).textContent);
    toast("命令已复制，请核对后在终端执行。");
  } catch { toast("剪贴板不可用，请手动复制。"); }
};
$("refresh").onclick = load;
$("add").onclick = () => openEditor("add");
$("prev").onclick = () => { page--; directory(); };
$("nextPage").onclick = () => { page++; directory(); };
document.querySelector(".toolbar").oninput = () => { page = 1; directory(); };
$("reset").onclick = () => {
  for (const id of ["query", "roleFilter", "group", "account", "host", "right"]) $(id).value = "";
  filter = "all";
  page = 1;
  directory();
};
load();
