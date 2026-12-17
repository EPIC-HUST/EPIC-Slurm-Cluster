"""Open OnDemand user registry. Run as the PUN user, never as root."""

from collections import deque
import grp
import json
import os
from pathlib import Path
import pwd
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import epic_user as cli  # Installed as a link to the reviewed controller checkout.


def administrator(policy):
    """Require both live membership and the effective groups of this PUN."""
    user = pwd.getpwuid(os.geteuid())
    live = set(os.getgrouplist(user.pw_name, user.pw_gid))
    current = live.intersection({os.getegid(), *os.getgroups()})
    if user.pw_uid == 0 or user.pw_name not in policy.protected:
        raise PermissionError
    role = policy.role(user.pw_name)
    if grp.getgrnam(role).gr_gid not in current:
        raise PermissionError
    return user.pw_name, role


def overview(root, policy, actor, role):
    """Read the same atomically published documents and date policy as the CLI."""
    data = cli.read_yaml(root / "registry.yml")
    policy.validate(data)
    baseline = root / "applied.yml"
    applied = cli.read_yaml(baseline) if baseline.exists() else None
    if applied:
        policy.validate(applied)
    day = cli.today()
    users = [dict(u, status=cli.status(u, day), role=policy.role(u["name"]),
                  protected=u["name"] in policy.protected,
                  can_edit=policy.can_modify(actor, u["name"], "edit") and not u["disabled"])
             for u in data["cluster_users"]]
    with (root / "history.jsonl").open(encoding="utf-8") as stream:
        recent = deque(stream, maxlen=100)
    # An append in progress may not yet have its terminating newline.
    history = [json.loads(line) for line in reversed(recent) if line.endswith("\n")]
    retries = {}
    for name in ("inflight", "expiry-inflight"):
        try:
            retries[name] = cli.read_yaml(root / f"{name}.yml")
        except FileNotFoundError:
            pass
    return dict(actor=actor, role=role, today=day.isoformat(), users=users, job=cli.web_job(root),
                groups=[g["name"] for g in data["access_groups"]],
                accounts=list(policy.accounts), hosts=sorted(policy.compute),
                revision=data["revision"], applied=(applied or {}).get("revision"),
                changes=cli.changes(data, applied), pending=(applied or {}).get("pending", {}),
                frozen=(applied or {}).get("expired_users", []),
                deferred=sorted(cli.deferred_hosts(applied, *retries.values())),
                retry=list(retries), history=history)


def command(body, policy, data, *, actor):
    """Translate a fixed form schema to one CLI edit. No raw options or shell."""
    require = cli.require
    require(isinstance(body, dict), "无效请求")
    action, name, revision = (body.get(k) for k in ("action", "name", "revision"))
    require(action in ("add", "edit", "renew", "disable", "enable"), "不支持此操作")
    require(isinstance(name, str) and re.fullmatch(r"[a-z_][a-z0-9_-]{0,31}", name),
            "用户名须以小写字母或下划线开头，最长 32 位")
    require(policy.can_modify(actor, name, action), "仅超级管理员可修改管理员的资源权限，管理员身份由配置维护")
    require(type(revision) is int, "缺少清单版本")
    users = cli.by_name(data["cluster_users"])
    require((name not in users) == (action == "add"), "用户名已存在或目标用户不存在")
    fields = {"action", "name", "revision"}
    args = [action, "--revision", str(revision), name]
    if action == "add":
        fields.add("uid")
        uid = body.get("uid")
        require(type(uid) is int and 10000 <= uid < 20000, "UID 必须在 10000 到 19999 之间")
        require(all(u["uid"] != uid for u in users.values()), "此 UID 已被占用")
        args += ["--uid", str(uid)]
    if action in ("add", "edit"):
        fields.update(("account", "groups", "access"))
        account, groups, access = (body.get(k) for k in ("account", "groups", "access"))
        require(isinstance(account, str) and account in policy.accounts, "请选择记账账户")
        allowed = [g["name"] for g in data["access_groups"]]
        require(isinstance(groups, list) and all(g in allowed for g in groups), "用户组无效")
        require(isinstance(access, dict) and set(access) == policy.compute, "节点列表有变动，请刷新")
        args += ["--account=" + account, "--groups=" + ",".join(groups)]
        for host, rights in access.items():
            require(isinstance(rights, list) and all(r in cli.RIGHTS for r in rights), "节点权限无效")
            args += ["--access", host + "=" + (",".join(rights) or "none")]
    if action in ("add", "renew"):
        fields.add("validity")
        value = body.get("validity")
        if value == "permanent":
            args.append("--permanent")
        elif type(value) is int and 0 < value <= 36500:
            args += ["--valid-days" if action == "add" else "--days", str(value)]
        else:
            require(isinstance(value, str) and cli.parse_date(value) > cli.today(), "截止日必须晚于今天")
            args += ["--expires", value]
    require(set(body) == fields, "请求字段与操作不匹配")
    return args


def deployment_command(body, policy):
    """Accept only known stages, inventory hostnames, revision and review digest."""
    cli.require(isinstance(body, dict) and set(body) - {"resume"} == {"stage", "revision", "defer", "plan_id"},
                "部署参数无效")
    stage, revision, hosts, digest = (body[k] for k in ("stage", "revision", "defer", "plan_id"))
    cli.require(stage in ("plan", "check", "apply") and type(revision) is int, "部署操作或版本无效")
    resume = body.get("resume", [])
    for names in (hosts, resume):
        cli.require(isinstance(names, list) and all(isinstance(h, str) and h in policy.compute for h in names)
                    and len(names) == len(set(names)), "节点无效")
    cli.require(set(hosts).isdisjoint(resume), "不能同时延后和恢复同一节点")
    args = ["web-deploy", stage, "--revision", str(revision)]
    if stage != "plan":
        cli.require(isinstance(digest, str) and re.fullmatch("[0-9a-f]{64}", digest), "请重新预览计划")
        args += ["--plan-id", digest]
    for host in hosts:
        args += ["--defer", host]
    for host in resume:
        args += ["--resume", host]
    return args


def save(env, policy, actor, *, deployment=False):
    """Reject simple cross-site requests and delegate only validated arguments."""
    if (env.get("HTTP_X_EPIC_USER") != "registry" or
            env.get("HTTP_SEC_FETCH_SITE", "same-origin") != "same-origin" or
            env.get("CONTENT_TYPE") != "application/json"):
        raise PermissionError
    size = int(env.get("CONTENT_LENGTH") or 0)
    cli.require(0 < size <= 16384, "请求大小无效")
    body = json.loads(env["wsgi.input"].read(size))
    data = cli.read_yaml(cli.REGISTRY / "registry.yml")
    args = deployment_command(body, policy) if deployment else command(body, policy, data, actor=actor)
    if body["revision"] != data["revision"]:
        return "409 Conflict", {"error": "清单已更新，请刷新后重新核对。"}
    result = subprocess.run(["/usr/bin/sudo", "-n", "--", "/usr/local/sbin/epic-user", *args],
                            stdin=subprocess.DEVNULL, capture_output=True, text=True,
                            encoding="utf-8", timeout=25)
    if result.returncode:
        if "revision changed" in result.stderr:
            return "409 Conflict", {"error": "清单已更新，请刷新后重新核对。"}
        if "registry busy" in result.stderr:
            return "409 Conflict", {"error": "清单正在部署或编辑中，请稍后重试。"}
        if deployment:
            for reason, message in [
                ("plan changed", "执行范围已变化，请刷新并重新检查。"),
                ("host not deferred", "延后节点已变化，请刷新后重新选择。"),
                ("check required", "请先用当前账号检查相同版本和节点范围。"),
                ("full deployment", "需要全量同步，请在控制节点终端处理。"),
            ]:
                if reason in result.stderr:
                    return "409 Conflict", {"error": message}
            return "503 Service Unavailable", {"error": "无法启动任务，请检查 epic-user 授权和 systemd 日志。"}
        error = result.stderr.strip()
        if not error.startswith("epic-user: "):
            error = "无法调用 epic-user，请核对控制节点的 sudo 授权和命令版本。"
        return "400 Bad Request", {"error": error[:300]}
    return "200 OK", json.loads(result.stdout) if deployment else {"saved": True}


def application(env, start_response):
    """Serve the app shell and a same-origin, non-cacheable JSON API."""
    status = "200 OK"
    try:
        policy = cli.Policy(cli.ANSIBLE)
        actor, role = administrator(policy)
        method, query = env["REQUEST_METHOD"], env.get("QUERY_STRING", "")
        if method == "GET" and query == "state":
            payload = overview(cli.REGISTRY, policy, actor, role)
        elif method == "GET" and query == "job":
            payload = cli.web_job(cli.REGISTRY)
        elif method == "POST" and query in ("save", "deploy"):
            status, payload = save(env, policy, actor, deployment=query == "deploy")
        elif method == "GET":
            payload = (HERE / "index.html").read_bytes()
        else:
            status, payload = "405 Method Not Allowed", {"error": "不支持此操作"}
    except PermissionError:
        status, payload = "403 Forbidden", {"error": "仅限已授权的 EPIC 管理员访问"}
    except subprocess.TimeoutExpired:
        status, payload = "503 Service Unavailable", {"error": "保存超时，请刷新核对清单后再操作。"}
    except ValueError as exc:
        status, payload = "400 Bad Request", {"error": str(exc)[:300]}
    except (OSError, KeyError, cli.yaml.YAMLError):
        status, payload = "503 Service Unavailable", {"error": "无法读取配置，请检查清单格式和权限。"}
    html = isinstance(payload, bytes)
    output = payload if html else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    mime = "text/html" if html else "application/json"
    start_response(status, [
        ("Content-Type", mime + "; charset=utf-8"), ("Cache-Control", "no-store"),
        ("X-Content-Type-Options", "nosniff"), ("X-Frame-Options", "DENY"),
        ("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; "
         "base-uri 'none'; object-src 'none'; form-action 'none'"),
    ])
    return [output]
