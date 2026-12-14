#!/usr/bin/env python3
"""Safely add TGEEK custom-local management to the existing MosDNS Rules view."""
from __future__ import annotations
import argparse
import hashlib
import json
import fnmatch
import re
import os
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(os.environ.get("TGEEK_LUCI_ROOT", "/")).resolve()
RULES = "/www/luci-static/resources/view/mosdns/rules.js"
ACL = "/usr/share/rpcd/acl.d/luci-app-mosdns.json"
BACKUPS = "/etc/mosdns/tgeek-luci-backup"
MARKER = "/* TGEEK-MOSDNS-CUSTOM-LOCAL-R2 */"
LEGACY_MARKERS = ("TGEEK-MOSDNS-CUSTOM-LOCAL-R1",)
STAGE = "/tmp/tgeek-mosdns-custom-local.stage"
CORE = "/usr/bin/tgeek-mosdns"

class IntegrationError(Exception):
    pass

def rp(path: str) -> Path:
    return ROOT / path.lstrip("/")

def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def rule_entry() -> str:
    return (
        "\n            /* TGEEK-MOSDNS-CUSTOM-LOCAL-R2 */\n"
        "            {\n"
        "                name: 'tgeek_force_local',\n"
        "                title: _('自定义国内域名'),\n"
        "                file: '/etc/mosdns/rule/tgeek-force-local-custom.txt',\n"
        "                tgeekTransactional: true,\n"
        "                desc: '<font color=\\'red\\'>'\n"
        "                    + _('用户维护的强制国内解析域名。domain:example.com 匹配主域名及子域名；full:host.example.com 仅匹配完整域名；纯域名默认按 domain 匹配。每行一条规则。')\n"
        "                    + '</font>'\n"
        "            }\n"
    )


OVERVIEW_MARKER = "/* TGEEK-MOSDNS-OVERVIEW-R2 */"

def add_overview(source: str) -> str:
    if OVERVIEW_MARKER in source:
        if source.count(OVERVIEW_MARKER) != 1 or "['overview']" not in source:
            raise IntegrationError("TGEEK 概览标记与内容不匹配")
        return source
    old_marker = "/* TGEEK-MOSDNS-OVERVIEW-R1 */"
    if old_marker in source:
        old_end = "return Promise.resolve(m.render()).then(node => E('div', {}, [tgeekOverview, node]));"
        if source.count(old_marker) != 1 or source.count(old_end) != 1:
            raise IntegrationError("无法唯一识别旧版运行概览")
        start = source.index(old_marker)
        finish = source.index(old_end, start) + len(old_end)
        source = source[:start] + "return m.render();" + source[finish:]
    anchor = re.compile(r"\breturn\s+m\.render\(\)\s*;?")
    matches = list(anchor.finditer(source))
    if len(matches) != 1:
        raise IntegrationError("无法唯一识别 Rules 页面渲染位置")
    replacement = r"""/* TGEEK-MOSDNS-OVERVIEW-R2 */
        const tgeekOverview = E('div', {'class': 'cbi-section'});
        const tgeekContent = E('div', {}, _('正在读取运行状态…'));
        const tgeekRefresh = E('button', {'class': 'cbi-button', 'type': 'button'}, _('刷新'));
        const adsSource = E('select', {'aria-label': _('广告规则来源')}, [
            E('option', {value: 'awa'}, 'AWAvenue'),
            E('option', {value: 'youtube'}, 'YouTube'),
            E('option', {value: 'both'}, _('两套广告规则'))
        ]);
        const adsUpdate = E('button', {'class': 'cbi-button', 'type': 'button'}, _('更新所选规则'));
        const adsReport = E('pre', {'aria-live': 'polite', style: 'white-space:pre-wrap'}, '');
        const nikkiState = E('p', {}, _('正在检查 Nikki 广告联动…'));
        const nikkiOn = E('button', {'class': 'cbi-button', 'type': 'button', disabled: true}, _('启用 Nikki 广告联动'));
        const nikkiOff = E('button', {'class': 'cbi-button', 'type': 'button', disabled: true}, _('关闭 Nikki 广告联动'));
        const inspectAds = () => fs.exec('/usr/bin/tgeek-mosdns', ['ads-status']).then(res => {
            if (!res || res.code !== 0) throw new Error(_('无法读取广告更新状态'));
            const lines = (res.stdout || '').trim().split('\n');
            const state = lines.shift();
            const linked = lines.shift();
            const nikkiLabels = {enabled: _('已配置开启'), disabled: _('未开启'), unavailable: _('未检测到 Nikki 配置')};
            nikkiState.textContent = _('Nikki YouTube 广告联动') + ' · ' + (nikkiLabels[linked] || _('无法确认'));
            nikkiOn.disabled = state === 'running' || linked !== 'disabled';
            nikkiOff.disabled = state === 'running' || linked !== 'enabled';
            const labels = {idle: _('本次开机尚无网页更新记录'), running: _('更新中'),
                            success: _('操作完成，请查看以下结果'), failed: _('操作失败，请查看以下日志')};
            adsReport.textContent = [labels[state] || _('未知状态'), ...lines].join('\n');
            adsUpdate.disabled = state === 'running';
            if (state === 'running' && adsReport.isConnected) window.setTimeout(inspectAds, 3000);
        }).catch(() => {
            adsReport.textContent = _('无法读取广告更新状态');
            adsUpdate.disabled = false;
        });
        const startAdsJob = args => {
            adsUpdate.disabled = nikkiOn.disabled = nikkiOff.disabled = true;
            fs.exec('/usr/bin/tgeek-mosdns', args).then(res => {
                if (!res || res.code !== 0) {
                    throw new Error(res ? (res.stderr || res.stdout || _('无法开始操作')) : _('无法开始操作'));
                }
                return inspectAds();
            }).catch(err => {
                adsReport.textContent = err.message;
                adsUpdate.disabled = false;
                nikkiOn.disabled = nikkiOff.disabled = false;
            });
        };
        adsUpdate.addEventListener('click', () => {
            if (window.confirm(_('更新生效时会重启 MosDNS，确认继续？')))
                startAdsJob(['ads-update', adsSource.value]);
        });
        const toggleLink = action => {
            if (window.confirm(_('变更联动可能重启 Nikki，确认继续？')))
                startAdsJob(['ads-nikki', action]);
        };
        nikkiOn.addEventListener('click', () => toggleLink('enable'));
        nikkiOff.addEventListener('click', () => toggleLink('disable'));
        tgeekOverview.append(E('h3', {}, _('DNS 运行概览')), tgeekRefresh, tgeekContent,
            E('h4', {}, _('广告规则更新')),
            E('p', {}, _('只更新已在原版 MosDNS 中启用并引用的规则。手工白名单请编辑下方白名单标签；设备注册域名请编辑自定义国内域名标签。')),
            adsSource, adsUpdate, nikkiState, nikkiOn, nikkiOff, adsReport);
        const tgeekReadOverview = () => {
            tgeekRefresh.disabled = true;
            return fs.exec('/usr/bin/tgeek-mosdns', ['overview']).then(res => {
                if (!res || res.code !== 0) throw new Error(_('无法读取运行概览'));
                const data = JSON.parse(res.stdout);
                const lan = data.lan || {}, dnsmasq = data.dnsmasq || {};
                const nikki = data.nikki || {}, mosdns = data.mosdns || {};
                const show = values => (values || []).join('、') || _('未发现显式配置');
                const unavailable = (item) => item.state === 'stopped' ? _('未运行') : _('无法读取');
                const add = (title, items) => E('div', {}, [
                    E('h4', {}, title), E('ul', {}, items.map(item => E('li', {}, item)))
                ]);
                const lanRows = (lan.listeners || []).map(row => row.service + ' ' + row.protocols.join('/').toUpperCase());
                const client = [lan.address ? lan.address + ':53 — ' +
                    (lanRows.join('、') || _('未确认监听进程')) : _('未读取到 LAN IPv4 地址')];
                if (dnsmasq.port !== undefined) {
                    const prefix = _('dnsmasq 配置端口') + ' ' + dnsmasq.port;
                    client.push(dnsmasq.port === 0 ? prefix + ' · ' + _('DNS 关闭') :
                        prefix + ' · ' + _('显式上游') + ' ' + show(dnsmasq.configured_upstreams));
                }
                client.push(_('此处显示路由器侧监听，客户端实际获得的 DNS 需在客户端确认。'));
                const direct = nikki.state === 'running' ? [
                    (nikki.direct.length ? show(nikki.direct) :
                        _('未配置独立 DIRECT；默认 nameserver') + ' ' + show(nikki.default)),
                    _('DIRECT 跟随规则') + ' · ' +
                        (nikki.follow_policy === true ? _('开启') : nikki.follow_policy === false ? _('关闭') : _('未显式配置'))
                ] : [unavailable(nikki)];
                const rules = mosdns.state === 'runtime_file' ? [
                    _('MosDNS 监听') + ' · ' + show(mosdns.listen),
                    _('国内上游') + ' · ' + show(mosdns.local),
                    _('国外上游') + ' · ' + show(mosdns.remote),
                    _('主流程顺序') + ' · ' + (mosdns.order.join(' → ') || _('无法识别')),
                    ...mosdns.rules.map(rule => rule.tag + ' · ' + show(rule.files.map(f =>
                        f.name + (f.missing ? '（' + _('文件缺失') + '）' :
                            f.modified ? ' (' + new Date(f.modified * 1000).toLocaleString() + ')' : '')))),
                    _('显示运行进程引用的配置和磁盘文件；单次查询命中与内存规则版本需结合日志确认。')
                ] : [unavailable(mosdns)];
                tgeekContent.replaceChildren(
                    add(_('客户端 DNS 入口'), client),
                    add(_('Nikki DIRECT 入口'), direct),
                    add(_('当前已加载规则'), rules)
                );
            }).catch(() => tgeekContent.replaceChildren(E('p', {}, _('无法读取运行概览，规则编辑仍可使用。'))))
                .finally(() => { tgeekRefresh.disabled = false; });
        };
        tgeekRefresh.addEventListener('click', tgeekReadOverview);
        tgeekReadOverview();
        return Promise.resolve(m.render()).then(node => {
            const container = E('div', {}, [tgeekOverview, node]);
            window.setTimeout(inspectAds, 0);
            return container;
        });"""
    match = matches[0]
    return source[:match.start()] + replacement + source[match.end():]


MANUAL_MARKER = "/* TGEEK-MOSDNS-MANUAL-WHITELIST-R1 */"

def protect_manual_whitelist(source: str) -> str:
    if MANUAL_MARKER in source:
        if source.count(MANUAL_MARKER) != 1 or "['custom-local','manual-write','--',content]" not in source:
            raise IntegrationError("手工白名单保护标记与内容不匹配")
        return source
    write = "if(rule.tgeekTransactional){\n                        const stage="
    remove = "o.remove=()=>{\n                if(rule.tgeekTransactional){"
    if source.count(write) != 1 or source.count(remove) != 1:
        raise IntegrationError("无法唯一识别已有 Rules 保存及清空逻辑")
    source = source.replace(write, """if(rule.file==='/etc/mosdns/rule/whitelist.txt'){
                        return tgeekManualWrite(content);
                    }
                    """ + write, 1)
    return source.replace(remove, """/* TGEEK-MOSDNS-MANUAL-WHITELIST-R1 */
            const tgeekManualWrite=content=>fs.exec('/usr/bin/tgeek-mosdns',['custom-local','manual-write','--',content])
                .then(res=>{
                    if(!res||res.code!==0) throw new Error(res?(res.stderr||res.stdout||''):_('手工白名单保存失败'));
                }).catch(e=>{handleSaveError(e);throw e;});
            if(rule.file==='/etc/mosdns/rule/whitelist.txt'){
                o.cfgvalue=()=>fs.exec('/usr/bin/tgeek-mosdns',['custom-local','manual-read'])
                    .then(res=>{
                        if(!res||res.code!==0) throw new Error(res?(res.stderr||res.stdout||''):_('手工白名单读取失败'));
                        return (res.stdout||'').trim();
                    });
            }
            o.remove=()=>{
                if(rule.file==='/etc/mosdns/rule/whitelist.txt') return tgeekManualWrite('');
                if(rule.tgeekTransactional){""", 1)


def patch_rules(source: str) -> str:
    if MARKER in source:
        return add_overview(protect_manual_whitelist(source))
    if any(marker in source for marker in LEGACY_MARKERS):
        raise IntegrationError("检测到旧版 TGEEK LuCI 扩展 R1；为避免重复标签，请先使用旧版集成脚本回退，再安装 R2")

    # sbwml luci-app-mosdns 1.7.14-r1 ships a compact/minified rules.js.
    # Match the array terminator by its following rules.forEach(), not by indentation.
    array_anchor = re.compile(r"\]\s*;\s*rules\s*\.\s*forEach\s*\(\s*rule\s*=>\s*\{")
    matches = list(array_anchor.finditer(source))
    if len(matches) != 1:
        raise IntegrationError("无法唯一识别当前 MosDNS Rules 数组结束位置；未修改原文件")
    rules_decl = re.search(r"\b(?:const|let|var)\s+rules\s*=\s*\[", source)
    if not rules_decl or matches[0].start() < rules_decl.end():
        raise IntegrationError("当前 rules.js 缺少受支持的 rules 数组声明；未修改原文件")

    # Match the existing write semantics while accepting minified and formatted JS.
    write_anchor = re.compile(
        r"const\s+content\s*=\s*\(\s*formvalue\s*&&\s*formvalue\.trim\(\)\s*\)\s*"
        r"\?\s*formvalue\.trim\(\)\.replace\(\s*/\\r\\n/g\s*,\s*'\\n'\s*\)\s*"
        r"\+\s*'\\n'\s*:\s*''\s*;\s*"
        r"return\s+fs\.write\(\s*rule\.file\s*,\s*content\s*\)\.catch\(\s*handleSaveError\s*\)\s*;"
    )
    write_matches = list(write_anchor.finditer(source))
    if len(write_matches) != 1:
        raise IntegrationError("当前 Rules 保存逻辑与受支持版本不匹配；未修改原文件")

    remove_anchor = re.compile(
        r"o\.remove\s*=\s*\(\s*\)\s*=>\s*fs\.write\(\s*rule\.file\s*,\s*''\s*\)\.catch\(\s*handleSaveError\s*\)\s*;"
    )
    remove_matches = list(remove_anchor.finditer(source))
    if len(remove_matches) != 1:
        raise IntegrationError("当前 Rules 删除处理逻辑与受支持版本不匹配；未修改原文件")

    # Insert one tab into the existing Rules page. No menu, controller or route is added.
    close = matches[0].start()
    patched = source[:close] + "," + rule_entry() + source[close:]

    transactional_write = r"""const content=(formvalue&&formvalue.trim())?formvalue.trim().replace(/\r\n/g,'\n')+'\n':'';
                    if(rule.tgeekTransactional){
                        const stage='/tmp/tgeek-mosdns-custom-local.stage';
                        return fs.write(stage,content)
                            .then(()=>fs.exec('/usr/bin/tgeek-mosdns',['custom-local','apply',stage]))
                            .then(res=>{
                                if(!res||res.code!==0){const detail=res?(res.stderr||res.stdout||''):'';throw new Error(_('自定义国内域名应用失败')+(detail?': '+detail:''));}
                                ui.addNotification(null,E('p',_('自定义国内域名已应用并通过验证。')),'success');
                            })
                            .catch(e=>{handleSaveError(e);throw e;});
                    }
                    return fs.write(rule.file,content).catch(handleSaveError);"""
    patched, count = write_anchor.subn(lambda _m: transactional_write, patched, count=1)
    if count != 1:
        raise IntegrationError("无法安全替换 Rules 保存逻辑；未修改原文件")

    transactional_remove = r"""o.remove=()=>{
                if(rule.tgeekTransactional){
                    const stage='/tmp/tgeek-mosdns-custom-local.stage';
                    return fs.write(stage,'')
                        .then(()=>fs.exec('/usr/bin/tgeek-mosdns',['custom-local','apply',stage]))
                        .then(res=>{if(!res||res.code!==0)throw new Error(res?(res.stderr||res.stdout||'Update failed'):'Update failed');})
                        .catch(e=>{handleSaveError(e);throw e;});
                }
                return fs.write(rule.file,'').catch(handleSaveError);
            };
            if(rule.tgeekTransactional){
                const rollback=s.taboption(rule.name,form.Button,'_tgeek_custom_local_rollback',_('回退上一版自定义国内域名'));
                rollback.inputtitle=_('恢复上一版规则');
                rollback.inputstyle='reset';
                rollback.onclick=()=>fs.exec('/usr/bin/tgeek-mosdns',['custom-local','rollback'])
                    .then(res=>{
                        if(!res||res.code!==0)throw new Error(res?(res.stderr||res.stdout||'Rollback failed'):'Rollback failed');
                        ui.addNotification(null,E('p',_('上一版自定义国内域名已恢复并通过验证。')),'success');
                        window.location.reload();
                    })
                    .catch(e=>{handleSaveError(e);throw e;});
            }"""
    patched, count = remove_anchor.subn(lambda _m: transactional_remove, patched, count=1)
    if count != 1:
        raise IntegrationError("无法安全替换 Rules 删除/回退逻辑；未修改原文件")
    return add_overview(protect_manual_whitelist(patched))


def _has_acl_permission(mapping: dict, path: str, permission: str) -> bool:
    for pattern, rights in mapping.items():
        if isinstance(rights, list) and fnmatch.fnmatchcase(path, pattern) and permission in rights:
            return True
    return False


def _ensure_acl_permission(mapping: dict, path: str, permission: str) -> None:
    if _has_acl_permission(mapping, path, permission):
        return
    rights = mapping.setdefault(path, [])
    if not isinstance(rights, list):
        raise IntegrationError(f"ACL {path} 权限结构异常")
    if permission not in rights:
        rights.append(permission)


def patch_acl(source: str) -> str:
    try:
        data = json.loads(source)
    except Exception as exc:
        raise IntegrationError(f"MosDNS LuCI ACL JSON 无法解析：{exc}")
    acl = data.get("luci-app-mosdns")
    if not isinstance(acl, dict):
        raise IntegrationError("ACL 中找不到 luci-app-mosdns 权限组")
    read = acl.setdefault("read", {})
    write = acl.setdefault("write", {})
    if not isinstance(read, dict) or not isinstance(write, dict):
        raise IntegrationError("ACL read/write 结构异常")
    read_file = read.setdefault("file", {})
    write_file = write.setdefault("file", {})
    if not isinstance(read_file, dict) or not isinstance(write_file, dict):
        raise IntegrationError("ACL file 权限结构异常")
    _ensure_acl_permission(read_file, CORE, "exec")
    _ensure_acl_permission(write_file, STAGE, "write")
    return json.dumps(data, ensure_ascii=False, indent="\t") + "\n"

def atomic_write(path: Path, data: bytes, mode: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".tgeek-new-{os.getpid()}")
    tmp.write_bytes(data)
    os.chmod(tmp, mode)
    os.replace(tmp, path)

def check() -> str:
    rules_path, acl_path = rp(RULES), rp(ACL)
    if not rules_path.is_file() or rules_path.is_symlink():
        raise IntegrationError(f"找不到兼容的现有 MosDNS Rules 页面：{RULES}")
    if not acl_path.is_file() or acl_path.is_symlink():
        raise IntegrationError(f"找不到现有 MosDNS ACL 文件：{ACL}")
    original_rules = rules_path.read_text(encoding="utf-8")
    original_acl = acl_path.read_text(encoding="utf-8")
    if any(marker in original_rules for marker in LEGACY_MARKERS):
        raise IntegrationError("检测到旧版 TGEEK LuCI 扩展 R1；请先用原 RC1 包执行 LuCI rollback，再安装本版，避免重复标签")
    if MARKER in original_rules:
        required = ("tgeek_force_local", "['custom-local','apply',stage]", "['custom-local','rollback']", "/etc/mosdns/rule/tgeek-force-local-custom.txt")
        if any(token not in original_rules for token in required):
            raise IntegrationError("LuCI 自定义域名标记存在，但页面内容不完整；请先回退或人工检查")
        acl = json.loads(original_acl)
        group = acl.get("luci-app-mosdns", {})
        read_file = group.get("read", {}).get("file", {})
        write_file = group.get("write", {}).get("file", {})
        if not _has_acl_permission(read_file, CORE, "exec"):
            raise IntegrationError("LuCI 页面已打补丁，但 ACL 缺少 TGEEK 主程序执行权限；请先运行回退或修复")
        if not _has_acl_permission(write_file, STAGE, "write"):
            raise IntegrationError("LuCI 页面已打补丁，但 ACL 缺少暂存文件写权限；请先运行回退或修复")
        patch_rules(original_rules)
        if OVERVIEW_MARKER in original_rules and MANUAL_MARKER in original_rules:
            return "已安装 TGEEK 自定义国内域名页面扩展"
        return "PASS：现有 TGEEK Rules 页面可加入只读运行概览"
    patch_rules(original_rules)
    patch_acl(original_acl)
    return "PASS：现有 MosDNS Rules 页面和 ACL 结构兼容；不会新增菜单"

def install() -> str:
    state = check()
    if state.startswith("已安装"):
        return state
    rules_path, acl_path = rp(RULES), rp(ACL)
    old_rules = rules_path.read_bytes()
    old_acl = acl_path.read_bytes()
    patched_rules = patch_rules(old_rules.decode("utf-8")).encode("utf-8")
    patched_acl = patch_acl(old_acl.decode("utf-8")).encode("utf-8")
    backup_root = rp(BACKUPS)
    backup_root.mkdir(parents=True, exist_ok=True)
    os.chmod(backup_root, 0o700)
    stamp = time.strftime("%Y%m%d-%H%M%S") + f"-{os.getpid()}"
    backup = backup_root / stamp
    suffix = 0
    while backup.exists():
        suffix += 1
        backup = backup_root / f"{stamp}-{suffix}"
    backup.mkdir(mode=0o700)
    (backup / "rules.js.original").write_bytes(old_rules)
    (backup / "acl.json.original").write_bytes(old_acl)
    state_data = {
        "rules_path": RULES,
        "acl_path": ACL,
        "rules_original_sha256": digest(old_rules),
        "rules_patched_sha256": digest(patched_rules),
        "acl_original_sha256": digest(old_acl),
        "acl_patched_sha256": digest(patched_acl),
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    (backup / "state.json").write_text(json.dumps(state_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (backup / "complete").write_text("TGEEK MosDNS LuCI overlay backup\n", encoding="ascii")
    latest = backup_root / "latest"
    atomic_write(latest, (backup.name + "\n").encode("utf-8"), 0o600)
    try:
        atomic_write(rules_path, patched_rules, rules_path.stat().st_mode & 0o777)
        atomic_write(acl_path, patched_acl, acl_path.stat().st_mode & 0o777)
    except Exception:
        atomic_write(rules_path, old_rules, rules_path.stat().st_mode & 0o777)
        atomic_write(acl_path, old_acl, acl_path.stat().st_mode & 0o777)
        raise
    cache = rp("/tmp/luci-indexcache")
    try:
        cache.unlink()
    except FileNotFoundError:
        pass
    return f"已扩展现有 MosDNS → Rules 页面，没有新增菜单。原始页面与 ACL 已备份：{backup}"

def rollback(force: bool = False) -> str:
    backup_root = rp(BACKUPS)
    latest = backup_root / "latest"
    if not latest.is_file():
        raise IntegrationError("没有可用的 LuCI 页面回退备份")
    name = latest.read_text(encoding="utf-8").strip()
    if not name or "/" in name or name in (".", ".."):
        raise IntegrationError("LuCI 回退记录路径异常")
    backup = backup_root / name
    if not (backup / "complete").is_file():
        raise IntegrationError("LuCI 回退备份不完整")
    state = json.loads((backup / "state.json").read_text(encoding="utf-8"))
    rules_path, acl_path = rp(RULES), rp(ACL)
    if not force:
        if digest(rules_path.read_bytes()) != state["rules_patched_sha256"]:
            raise IntegrationError("rules.js 在安装后又被修改；为避免覆盖用户改动，拒绝回退。确认后可用 rollback --force")
        if digest(acl_path.read_bytes()) != state["acl_patched_sha256"]:
            raise IntegrationError("MosDNS ACL 在安装后又被修改；为避免覆盖用户改动，拒绝回退。确认后可用 rollback --force")
    atomic_write(rules_path, (backup / "rules.js.original").read_bytes(), rules_path.stat().st_mode & 0o777)
    atomic_write(acl_path, (backup / "acl.json.original").read_bytes(), acl_path.stat().st_mode & 0o777)
    cache = rp("/tmp/luci-indexcache")
    try:
        cache.unlink()
    except FileNotFoundError:
        pass
    return f"已恢复原版 MosDNS Rules 页面和 ACL：{backup}"

def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("check", "install", "rollback"))
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.command == "check":
            print(check())
        elif args.command == "install":
            print(install())
        else:
            print(rollback(force=args.force))
        return 0
    except Exception as exc:
        print(f"[TGEEK LuCI integration] ERROR: {exc}", file=sys.stderr)
        return 1

if __name__ == "__main__":
    sys.exit(main())
