#!/usr/bin/env python3
"""Recover a missing TGEEK managed block while preserving the last generated trust list."""
import argparse
import os
from pathlib import Path
import shutil
import stat
import tempfile

START = b"# >>> TGEEK-MOSDNS-MANAGED RULES >>>"
END = b"# <<< TGEEK-MOSDNS-MANAGED RULES <<<"
RULE = "etc/mosdns/rule/whitelist.txt"
CUSTOM = "etc/mosdns/rule/tgeek-force-local-custom.txt"
TRUSTED = "var/etc/tgeek-mosdns-trusted.txt"
INIT = "etc/init.d/mosdns"
LOCK = "var/lock/tgeek-mosdns-v21.lock"


def replacement(current, custom, trusted):
    lines = current.split(b"\n")
    markers = [(i, line) for i, line in enumerate(lines) if line in (START, END)]
    kinds = [line for _, line in markers]
    if kinds == [START, END]:
        return None
    if markers:
        raise ValueError("现有标记重复、残缺或顺序异常，需要人工核对")
    suffix = b"\n" + custom
    if not trusted or not trusted.endswith(suffix):
        raise ValueError("留存的可信列表与当前自定义规则无法精确对应")
    prefix = trusted[:-len(suffix)]
    if (prefix and not prefix.endswith(b"\n")) or any(
        line in (START, END) for line in prefix.split(b"\n")
    ):
        raise ValueError("无法确认旧白名单边界")
    previous = prefix.split(b"\n")
    if any(line.strip() and line not in previous for line in lines):
        raise ValueError("当前白名单有旧可信列表未包含的条目，需要核对其原有优先级")
    return prefix + START + b"\n" + END + b"\n"


def read_regular(path):
    st = path.lstat()
    if not stat.S_ISREG(st.st_mode):
        raise ValueError(f"文件类型异常：{path}")
    return path.read_bytes(), st


def repair(root, check=False):
    lock = root / LOCK
    lock.parent.mkdir(parents=True, exist_ok=True)
    try:
        lock.mkdir()
    except FileExistsError as exc:
        raise ValueError("已有 TGEEK 事务正在执行") from exc
    try:
        init, _ = read_regular(root / INIT)
        if b"# TGEEK-ADFIX-V1" not in init:
            raise ValueError("未识别到已部署的 TGEEK 生成器")
        rule = root / RULE
        current, st = read_regular(rule)
        markers = [line for line in current.split(b"\n") if line in (START, END)]
        if markers == [START, END]:
            return "托管标记已经完整，未修改。"
        custom, _ = read_regular(root / CUSTOM)
        trusted, _ = read_regular(root / TRUSTED)
        candidate = replacement(current, custom, trusted)
        if candidate is None:
            return "托管标记已经完整，未修改。"
        if check:
            return "可以精确恢复托管标记，未修改规则。"
        backup = Path(tempfile.mkdtemp(prefix="tgeek-whitelist-", dir=root / "root"))
        backup_file = backup / rule.name
        shutil.copy2(rule, backup_file)
        fd, temp = tempfile.mkstemp(prefix=".whitelist-repair-", dir=rule.parent)
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(candidate)
                os.fchown(handle.fileno(), st.st_uid, st.st_gid)
                os.fchmod(handle.fileno(), stat.S_IMODE(st.st_mode))
                handle.flush()
                os.fsync(handle.fileno())
            if any(read_regular(root / path)[0] != expected for path, expected in
                   ((RULE, current), (CUSTOM, custom), (TRUSTED, trusted), (INIT, init))):
                raise ValueError("检查期间文件发生变化，已停止写入")
            os.replace(temp, rule)
        finally:
            Path(temp).unlink(missing_ok=True)
        return f"托管标记已恢复，未重启服务。原白名单备份：{backup_file}"
    finally:
        lock.rmdir()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="只检查，验证结束后释放事务锁")
    args = parser.parse_args()
    try:
        if os.geteuid() != 0 or not Path("/etc/openwrt_release").is_file():
            raise ValueError("请在 OpenWrt root SSH 会话运行")
        print(repair(Path("/"), args.check))
    except (OSError, ValueError) as exc:
        parser.exit(1, f"ERROR: {exc}\n")
