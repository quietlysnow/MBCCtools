#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
生成「多账号轮换」的实例配置（方案 A：每个账号一个实例，互相接龙）。

每个实例的队列形如：
    切换账号(账号i) → 倒计时(20s) → 日常任务… → 切换实例(下一个实例)
默认只跑一轮。最后一个实例不追加切换任务，可另行配置收尾。--loop 恢复循环。

关闭 MFA 后执行，账号须已在本机登录过。建议用 --prompt 交互输入，避免进入命令历史。
生成前备份整个 config。配置和备份含账号信息，请勿分享。
"""
import getpass
import re
import argparse
import io
import json
import os
import shutil
import time


def load(path):
    with io.open(path, "r", encoding="utf-8-sig") as f:
        return json.load(f)


def save(path, obj):
    with io.open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
        f.write("\n")


def switch_item(template, account):
    return {
        "name": "切换账号",
        "entry": "切换账号",
        "default_check": True,
        "doc": template["doc"],
        "option": [{"name": "账号切换", "index": 0, "data": {"账号": account}}],
    }


def countdown(seconds):
    """切换账号后等首页渲染完，避免右侧菜单还没出来就去识别"""
    return {
        "name": "倒计时",
        "entry": "CountdownAction",
        "default_check": True,
        "description": "SpecialTask_CountdownDesc",
        "pipeline_override": {
            "CountdownAction": {
                "action": "Custom",
                "custom_action": "CountdownAction",
                "custom_action_param": {"seconds": seconds},
            }
        },
    }


def switch_instance(target):
    return {
        "name": "切换实例",
        "entry": "SwitchInstanceAction",
        "default_check": True,
        "description": "SpecialTask_SwitchInstanceDesc",
        "pipeline_override": {
            "SwitchInstanceAction": {
                "action": "Custom",
                "custom_action": "SwitchInstanceAction",
                "custom_action_param": {"target_instance": target},
            }
        },
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config-dir", required=True, help="MFA 的 config 目录")
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--accounts", nargs="+", help="按顺序指定手机号，会保留在命令历史中")
    group.add_argument("--prompt", type=int, metavar="N", help="交互输入 N 个账号")
    ap.add_argument("--loop", action="store_true", help="最后一个实例切回首个实例，持续循环")
    ap.add_argument("--check", action="store_true", help="只检查输入与队列，不写配置")
    ap.add_argument("--settle-seconds", type=int, default=20, help="切号后等待首页渲染的秒数")
    args = ap.parse_args()

    cfg_dir = os.path.abspath(args.config_dir)
    inst_dir = os.path.join(cfg_dir, "instances")
    default_path = os.path.join(inst_dir, "default.json")
    if not os.path.exists(default_path):
        raise SystemExit("找不到 %s，请先让 MFA 至少启动过一次" % default_path)

    if args.settle_seconds < 0:
        ap.error("等待秒数不能为负数")
    accounts = args.accounts or [
        getpass.getpass("第 %d 个账号：" % (i + 1)).strip() for i in range(args.prompt)
    ]
    if not accounts or any(not re.fullmatch(r"1[0-9]{10}", value) for value in accounts):
        ap.error("请提供有效的 11 位手机号")
    if len(set(accounts)) != len(accounts):
        ap.error("账号不能重复")
    if args.loop and len(accounts) < 2:
        ap.error("循环至少需要两个账号")
    ids = ["default"] + ["acc%d" % (i + 1) for i in range(1, len(accounts))]
    names = ["配置 %d" % (i + 1) for i in range(len(accounts))]

    base = load(default_path)
    if base.get("Resource") != "官服":
        ap.error("切换账号仅支持官服")
    gpath = os.path.join(cfg_dir, "config.json")
    g = load(gpath)
    existing = set(filter(None, g.get("Instances.List", "").split(",")))
    if existing.difference(ids):
        ap.error("现有实例不在生成范围内，请使用独立配置目录，避免隐藏其他实例")
    items = base["TaskItems"]
    switch_tpl = next((t for t in items if t.get("entry") == "切换账号"), {"doc": []})
    # 模板可能已有收尾程序。禁止克隆这些程序到中间账号。
    skip = {"切换账号", "启动", "SwitchInstanceAction", "CountdownAction", "CustomProgramAction"}
    daily = [t for t in items if t["entry"] not in skip]
    if not args.check:
        backup = os.path.join(os.path.dirname(cfg_dir), "backup",
                              "config-" + time.strftime("%Y%m%d-%H%M%S"))
        shutil.copytree(cfg_dir, backup)
        print("已备份 config 到 %s" % backup)

    for i, (iid, name, account) in enumerate(zip(ids, names, accounts)):
        nxt = names[(i + 1) % len(names)]
        queue = [switch_item(switch_tpl, account), countdown(args.settle_seconds)]
        queue += [json.loads(json.dumps(t)) for t in daily]
        if i + 1 < len(ids) or args.loop:
            queue.append(switch_instance(nxt))
        else:
            nxt = "结束"

        cfg = dict(base)
        cfg["InstanceName"] = name
        cfg["TaskItems"] = queue
        cfg["CurrentTasks"] = ["%s<|||>%s" % (t["name"], t["entry"]) for t in queue]
        # 切实例后目标实例的连接目标是空的，靠这两个开关自动重新扫描设备
        cfg["RetryOnDisconnected"] = True
        cfg["AutoDetectOnConnectionFailed"] = True
        cfg["RememberAdb"] = True
        if not args.check:
            save(os.path.join(inst_dir, iid + ".json"), cfg)
        print("[实例] %s %s -> %s，队列 %d 项" % (iid, name, nxt, len(queue)))

    if args.check:
        return
    g["Instances.List"] = ",".join(ids)
    g["Instances.Order"] = ",".join(ids)
    g["Instances.LastActive"] = ids[0]
    g["Instances.LastActiveName"] = names[0]
    save(gpath, g)
    print("Instances.List = %s" % g["Instances.List"])


if __name__ == "__main__":
    main()
