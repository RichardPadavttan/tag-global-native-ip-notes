#!/usr/bin/env python3
"""Offline TAG Internet plan comparison and basic fit advisor."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA = ROOT / "data" / "tag_plans_2026.json"


class AdvisorError(ValueError):
    pass


def load_data(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise AdvisorError(f"file not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise AdvisorError(f"invalid JSON: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("plans"), list):
        raise AdvisorError("plan data must contain a plans list")
    return data


def display_price(value: float | None) -> str:
    return "未提供" if value is None else f"{value:g}"


def plan_line(plan: dict[str, Any]) -> str:
    devices = plan.get("devices")
    device_text = "未提供" if devices is None else str(devices)
    speed = plan.get("speed_mbps")
    speed_text = "未提供" if speed is None else f"{speed}M"
    if plan.get("comparison_class") == "one_time_volume":
        volume = f"{plan['volume_gb_per_cycle']}G 一次性"
    else:
        volume = f"{plan['volume_gb_per_month']}G/月"
    return (
        f"{plan['name']}: ¥{plan['price_cny']:g}/{plan['billing_cycle']}，"
        f"折合 ¥{plan['monthly_equivalent_cny']:.2f}/月；{volume}；"
        f"¥{plan['effective_cny_per_gb']:.4f}/GB；设备 {device_text}；速率 {speed_text}"
    )


def matches(plan: dict[str, Any], devices: int | None, monthly_gb: float | None, budget: float | None) -> bool:
    if devices is not None:
        limit = plan.get("devices")
        if limit is not None and limit < devices:
            return False
    if monthly_gb is not None:
        if plan.get("comparison_class") == "one_time_volume":
            return False
        if plan["volume_gb_per_month"] < monthly_gb:
            return False
    if budget is not None and plan["monthly_equivalent_cny"] > budget:
        return False
    return True


def print_header(data: dict[str, Any]) -> None:
    service = data["service"]
    coverage = service["coverage"]
    restrictions = service["restrictions"]
    print(f"{service['name']} 选档速查（参数日期 {data['as_of']}）")
    print(
        f"协议 {service['protocol']}；线路 {coverage['line_count_at_least']}+；"
        f"冷门国家 {coverage['cold_country_count_at_least']}+；原生家宽节点需按当期列表核对。"
    )
    print(
        "使用限制：仅" + restrictions["allowed_region"] + "使用；"
        + "、".join(restrictions["unavailable_regions"])
        + "不可用；TikTok 不作保证。"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compare TAG Internet plans from local JSON.")
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA, help="local plan JSON")
    parser.add_argument("--devices", type=int, help="required device count")
    parser.add_argument("--monthly-gb", type=float, help="required monthly volume")
    parser.add_argument("--budget-cny", type=float, help="maximum monthly-equivalent budget")
    args = parser.parse_args(argv)
    if args.devices is not None and args.devices < 1:
        print("devices must be at least 1", file=sys.stderr)
        return 2
    if args.monthly_gb is not None and args.monthly_gb < 0:
        print("monthly-gb cannot be negative", file=sys.stderr)
        return 2
    try:
        data = load_data(args.data)
    except AdvisorError as exc:
        print(f"advisor failed: {exc}", file=sys.stderr)
        return 1

    print_header(data)
    selected = [
        plan
        for plan in data["plans"]
        if matches(plan, args.devices, args.monthly_gb, args.budget_cny)
    ]
    if not selected:
        print("\n没有完全匹配的档位；请放宽设备数、月流量或月均预算。")
        return 0

    print("\n候选档位：")
    for plan in selected:
        print("- " + plan_line(plan))
    print("\n提醒：Special 是 200G 一次性流量，不能按每月 200G 比较。")
    print("提醒：月流量档位的具体重置日未在参数集中给出，下单前需核对订单页。")
    print("提醒：设备数或速率为“未提供”时，不要自行按最高值推定。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
