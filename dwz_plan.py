#!/usr/bin/env python3
"""
dwz_plan — turn a Terraform plan (or state) into plain language + cost.

Terraform's plan answers "what HCL changed". It does not answer the two
questions that matter to whoever pays the bill:
  "what am I about to create, in words?"  and  "how much does it cost —
  and how much do I save if I tear it down?"

USAGE
  # Plan (what would change) — creates nothing:
  terraform plan -out plan.bin && terraform show -json plan.bin | python3 dwz_plan.py
  python3 dwz_plan.py sample-plan.json

  # Inventory (what is running NOW, for teardown) — reads local state only:
  terraform show -json | python3 dwz_plan.py
"""
import json
import sys

# Estimated monthly cost in USD. "*" = any value of the "plan" field.
PRICING = {
    "render_web_service":      {"free": 0, "starter": 7, "standard": 25,
                                "pro": 85, "pro_plus": 175, "pro_max": 225,
                                "pro_ultra": 450},
    "render_background_worker": {"free": 0, "starter": 7, "standard": 25,
                                 "pro": 85},
    "render_postgres":         {"free": 0, "basic_256mb": 6, "basic_1gb": 19,
                                "basic_4gb": 95, "pro_4gb": 100, "pro_8gb": 185},
    "render_redis":            {"free": 0, "starter": 10, "standard": 32},
    "render_static_site":      {"*": 0},
    "github_repository":       {"*": 0},
    "github_repository_file":  {"*": 0},
    "github_branch":           {"*": 0},
}

FRIENDLY = {
    "render_web_service":       "web service (Render)",
    "render_background_worker": "worker (Render)",
    "render_postgres":          "Postgres (Render)",
    "render_redis":             "Redis (Render)",
    "render_static_site":       "static site (Render)",
    "github_repository":        "GitHub repo",
    "github_repository_file":   "file in repo",
    "github_branch":            "GitHub branch",
}

UNKNOWN = object()  # sentinel: cost not in table


def friendly(rtype):
    return FRIENDLY.get(rtype, rtype)


def monthly_cost(rtype, after):
    """Return (cost:int|UNKNOWN, plan_label:str|None)."""
    table = PRICING.get(rtype)
    if table is None:
        return UNKNOWN, None
    if "*" in table:
        return table["*"], None
    plan = (after or {}).get("plan")
    if plan in table:
        return table[plan], plan
    return UNKNOWN, plan


def label_name(after, fallback):
    after = after or {}
    return after.get("name") or after.get("file") or fallback


def fmt_cost(cost, plan):
    if cost is UNKNOWN:
        return f"? ({plan})" if plan else "?"
    if cost == 0:
        return f"free ({plan})" if plan else "free"
    return f"~${cost}/mo" + (f" ({plan})" if plan else "")


def color(s, c):
    codes = {"g": 32, "y": 33, "r": 31, "b": 34, "dim": 2, "bold": 1}
    if not sys.stdout.isatty():
        return s
    return f"\033[{codes[c]}m{s}\033[0m"


def render_group(title, icon, items):
    if not items:
        print(f"  {icon} {title}   " + color("nothing", "dim"))
        return
    print(f"  {icon} {title}")
    for friendly_name, rtype, nm, cost_str in items:
        print(f"     • {friendly_name:<22} {nm:<26} {cost_str}")


def main():
    raw = sys.stdin.read() if len(sys.argv) < 2 else open(sys.argv[1]).read()
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        sys.exit("Input is not valid Terraform JSON (use `terraform show -json ...`).")

    # --- PLAN mode (resource_changes) ---
    if "resource_changes" in data:
        creates, updates, deletes = [], [], []
        total = 0
        unknown = False
        save_total = 0
        save_unknown = False
        for rc in data["resource_changes"]:
            actions = rc.get("change", {}).get("actions", [])
            after = rc.get("change", {}).get("after") or {}
            rtype = rc.get("type", "?")
            nm = label_name(after, rc.get("name", "?"))
            cost, plan = monthly_cost(rtype, after)
            row = (friendly(rtype), rtype, nm, fmt_cost(cost, plan))
            if actions == ["create"]:
                creates.append(row)
                if cost is UNKNOWN:
                    unknown = True
                else:
                    total += cost
            elif "delete" in actions and "create" in actions:
                updates.append(row)  # replace
            elif actions == ["update"]:
                updates.append(row)
            elif actions == ["delete"]:
                deletes.append(row)
                if cost is UNKNOWN:
                    save_unknown = True
                else:
                    save_total += cost

        print()
        print(color("📋 PLAN", "bold"))
        print()
        render_group("CREATE ", color("✅", "g"), creates)
        print()
        render_group("CHANGE ", "✏️ ", updates)
        render_group("DESTROY", color("🔥", "r"), deletes)
        print()
        print("  " + "─" * 48)
        if creates:
            approx = "~" if not unknown else "at least ~"
            suffix = "  (some resources have unknown cost: partial estimate)" if unknown else ""
            print(f"  Estimated cost: {color(approx + '$' + str(total) + ' / month', 'y')}"
                  f"     Resources to create: {len(creates)}{suffix}")
        if deletes:
            approx = "~" if not save_unknown else "at least ~"
            print(f"  {color('💸 Estimated savings: ' + approx + '$' + str(save_total) + ' / month', 'g')}")
            print(color("  You can tear it all down safely.", "dim"))
        print()
        return

    # --- INVENTORY mode (current state) ---
    resources = (data.get("values", {})
                     .get("root_module", {})
                     .get("resources", []))
    if not resources:
        print()
        print(color("📦 INVENTORY", "bold") + " — nothing running. "
              + color("Cost: $0/month.", "g"))
        print()
        return

    total = 0
    unknown = False
    rows = []
    for r in resources:
        rtype = r.get("type", "?")
        after = r.get("values", {})
        nm = label_name(after, r.get("name", "?"))
        cost, plan = monthly_cost(rtype, after)
        if cost is UNKNOWN:
            unknown = True
        else:
            total += cost
        rows.append((rtype, nm, fmt_cost(cost, plan)))

    print()
    print(color("📦 RUNNING NOW", "bold"))
    print()
    for rtype, nm, cost_str in rows:
        print(f"     • {friendly(rtype):<22} {nm:<26} {cost_str}")
    print()
    print("  " + "─" * 48)
    approx = "~" if not unknown else "at least ~"
    print(f"  Costs you: {color(approx + '$' + str(total) + ' / month', 'y')}"
          f"     Resources running: {len(rows)}")
    print(color("  → `terraform destroy` tears it all down.", "dim"))
    print()


if __name__ == "__main__":
    main()
