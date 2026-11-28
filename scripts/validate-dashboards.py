#!/usr/bin/env python3
"""Validate provisioned Grafana dashboard JSON files."""

from __future__ import annotations

import glob
import json
import re
import sys
from pathlib import Path
from typing import Any

DASHBOARDS_GLOB = "grafana/provisioning/dashboards/**/*.json"
ALLOWED_DATASOURCE_UIDS = {"prometheus", "tempo", "loki", "-- Grafana --"}
REQUIRED_DASHBOARD_UIDS = {
    "stravin-overview",
    "stravin-core",
    "stravin-valkey",
    "stravin-loadgen",
    "stravin-events",
    "stravin-platform-web-auth",
    "stravin-platform-review-index",
    "stravin-platform-run-gate",
    "stravin-temporal",
}
DASHBOARD_LINK_RE = re.compile(r"^/d/([A-Za-z0-9_-]+)(?:[/?#].*)?$")


def collect_datasources(obj: Any, path: str, found: list[tuple[str, str]]) -> None:
    if isinstance(obj, dict):
        ds = obj.get("datasource")
        if isinstance(ds, dict) and "uid" in ds:
            found.append((path, str(ds["uid"])))
        for key, value in obj.items():
            collect_datasources(value, f"{path}.{key}", found)
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            collect_datasources(item, f"{path}[{idx}]", found)


def collect_dashboard_links(obj: Any, path: str, found: list[tuple[str, str]]) -> None:
    if isinstance(obj, dict):
        url = obj.get("url")
        if isinstance(url, str):
            match = DASHBOARD_LINK_RE.match(url)
            if match:
                found.append((path, match.group(1)))
        for key, value in obj.items():
            collect_dashboard_links(value, f"{path}.{key}", found)
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            collect_dashboard_links(item, f"{path}[{idx}]", found)


def main() -> int:
    files = sorted(glob.glob(DASHBOARDS_GLOB, recursive=True))
    if not files:
        print(f"ERROR: no dashboard JSON files found matching {DASHBOARDS_GLOB}", file=sys.stderr)
        return 1

    errors: list[str] = []
    seen_uids: dict[str, str] = {}
    all_links: list[tuple[str, str, str]] = []

    for filepath in files:
        try:
            with Path(filepath).open("r", encoding="utf-8") as fh:
                data = json.load(fh)
        except json.JSONDecodeError as exc:
            errors.append(f"{filepath}: invalid JSON: {exc}")
            continue

        if not isinstance(data, dict):
            errors.append(f"{filepath}: root JSON value must be an object")
            continue

        uid = data.get("uid")
        if not isinstance(uid, str) or not uid.strip():
            errors.append(f"{filepath}: missing or empty string 'uid'")
        elif uid in seen_uids:
            errors.append(f"{filepath}: duplicate uid '{uid}' (already defined in {seen_uids[uid]})")
        else:
            seen_uids[uid] = filepath

        title = data.get("title")
        if not isinstance(title, str) or not title.strip():
            errors.append(f"{filepath}: missing or empty string 'title'")

        panels = data.get("panels")
        if not isinstance(panels, list) or len(panels) == 0:
            errors.append(f"{filepath}: 'panels' must be a non-empty list")
        else:
            non_row = [p for p in panels if isinstance(p, dict) and p.get("type") != "row"]
            if not non_row:
                errors.append(f"{filepath}: must contain at least one non-row panel")
            panel_ids: set[int] = set()
            for idx, panel in enumerate(panels):
                if not isinstance(panel, dict):
                    errors.append(f"{filepath}: panels[{idx}] is not an object")
                    continue
                pid = panel.get("id")
                if not isinstance(pid, int):
                    errors.append(f"{filepath}: panels[{idx}] missing integer 'id'")
                elif pid in panel_ids:
                    errors.append(f"{filepath}: duplicate panel id {pid}")
                else:
                    panel_ids.add(pid)

        ds_refs: list[tuple[str, str]] = []
        collect_datasources(data, "$", ds_refs)
        for loc, ds_uid in ds_refs:
            if ds_uid not in ALLOWED_DATASOURCE_UIDS:
                errors.append(
                    f"{filepath}: invalid datasource uid '{ds_uid}' at {loc} "
                    f"(allowed: {sorted(ALLOWED_DATASOURCE_UIDS)})"
                )

        link_refs: list[tuple[str, str]] = []
        collect_dashboard_links(data, "$", link_refs)
        for loc, target_uid in link_refs:
            all_links.append((filepath, loc, target_uid))

    missing_required = sorted(REQUIRED_DASHBOARD_UIDS - set(seen_uids.keys()))
    if missing_required:
        errors.append(f"Missing required dashboard UIDs: {', '.join(missing_required)}")

    for filepath, loc, target_uid in all_links:
        if target_uid not in seen_uids:
            errors.append(
                f"{filepath}: broken dashboard drill-down link '/d/{target_uid}' at {loc} "
                f"(known UIDs: {sorted(seen_uids.keys())})"
            )

    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1

    print(
        f"Validated {len(files)} dashboard JSON files "
        f"({len(seen_uids)} unique UIDs, {len(all_links)} drill-down links OK)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
