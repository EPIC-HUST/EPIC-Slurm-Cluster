// Use OOD's read-only Active Jobs feed. Mutating actions stay on the native page.
(() => {
  "use strict";
  const jobIds = new Intl.Collator("en", { numeric: true });
  const shortName = name => String(name).replace(/^epic-cluster-compute-([\w-]+)$/, (_, id) => id.toUpperCase());

  function duration(seconds) {
    if (seconds == null || !Number.isFinite(Number(seconds)) || seconds < 0) return "—";
    const parts = [Math.floor(seconds / 3600), Math.floor(seconds / 60) % 60, Math.floor(seconds % 60)];
    return parts.map(value => String(value).padStart(2, "0")).join(":");
  }

  async function read(url) {
    const response = await fetch(url, {
      credentials: "same-origin", mode: "same-origin", cache: "no-store",
      signal: AbortSignal.timeout(15000)
    });
    if (!response.ok) throw new Error("Dashboard request failed");
    return response;
  }

  async function updateJobs(panel) {
    const table = panel.querySelector("table");
    const message = panel.querySelector(".epic-placeholder");
    const count = panel.querySelector("#epic-job-count");
    try {
      const result = await (await read(panel.dataset.source)).json();
      if (!Array.isArray(result.data) || result.errors?.length) throw new Error("Incomplete job data");
      // OOD 4.2 streams batches of up to 3000 jobs. Check ownership again
      // here so an unexpected filter change cannot mix users in this view.
      // Sort across batches, including numeric array indexes such as 42_2 and 42_10.
      const jobs = result.data.flat()
        .filter(job => job.username === panel.dataset.owner)
        .sort((a, b) => jobIds.compare(a.pbsid, b.pbsid));
      const body = document.createElement("tbody");
      for (const job of jobs) {
        const row = body.insertRow();
        for (const value of [job.pbsid, job.jobname, job.account, duration(job.walltime_used)]) {
          const cell = row.insertCell();
          cell.textContent = value || "—";
          cell.title = String(value ?? "");
        }
        const queue = row.insertCell();
        queue.textContent = job.queue ? shortName(job.queue) : "—";
        queue.title = job.queue || "";
        const badge = document.createElement("span");
        badge.className = "epic-indicator";
        badge.dataset.state = job.status || "unknown";
        badge.textContent = badge.dataset.state.replaceAll("_", " ").replace(/^./, c => c.toUpperCase());
        row.insertCell().append(badge);
      }
      table.tBodies[0].replaceWith(body);
      count.textContent = jobs.length;
      table.hidden = !jobs.length;
      message.hidden = !!jobs.length;
      message.textContent = "暂无运行或排队中的作业。";
    } catch {
      table.hidden = true;
      count.textContent = "";
      message.hidden = false;
      message.textContent = "暂时无法读取作业，请打开 Active Jobs 查看。";
    }
  }

  async function updateNodes(panel) {
    try {
      const html = await (await read(panel.dataset.refresh)).text();
      const next = new DOMParser().parseFromString(html, "text/html").getElementById("epic-nodes");
      if (!next) throw new Error("Missing node report");
      const scroll = panel.querySelector(".epic-list").scrollLeft;
      panel.replaceChildren(...next.childNodes);
      panel.querySelector(".epic-list").scrollLeft = scroll;
    } catch {
      panel.querySelector(".epic-heading span").textContent = "Unavailable";
      const message = document.createElement("p");
      message.className = "epic-placeholder";
      message.textContent = "节点状态刷新失败，稍后自动重试。";
      panel.querySelector(".epic-list").replaceChildren(message);
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    const nodes = document.getElementById("epic-nodes");
    const jobs = document.getElementById("epic-jobs");
    if (!nodes && !jobs) return;
    // The node snapshot is already rendered on the first page load.
    let timer, running = false;
    async function refresh(initial = false) {
      clearTimeout(timer);
      if (document.hidden || running) return;
      running = true;
      try {
        await Promise.all([nodes && !initial && updateNodes(nodes), jobs && updateJobs(jobs)]);
      } finally {
        running = false;
        if (!document.hidden) timer = setTimeout(refresh, 30000);
      }
    }
    document.addEventListener("visibilitychange", () => refresh());
    refresh(true);
  });
})();
