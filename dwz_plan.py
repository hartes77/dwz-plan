#!/usr/bin/env python3
"""
dwz_plan — traduce un piano (o uno stato) Terraform in linguaggio umano + costi.

Il cuore di DeployWizard 2.0: niente HCL da 200 righe, ma
"Creo: 1 repo, 1 web service, 1 Postgres. Costo ~$X/mese. Distruggo: niente."

USO
  # Piano (cosa cambierebbe) — non crea nulla:
  terraform plan -out plan.bin && terraform show -json plan.bin | python3 dwz_plan.py
  python3 dwz_plan.py sample-plan.json

  # Inventario (cosa è acceso ORA, per il teardown) — legge solo lo stato locale:
  terraform show -json | python3 dwz_plan.py
"""
import json
import sys

# Costo mensile stimato in USD. "*" = qualunque valore del campo "plan".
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
    "render_static_site":       "sito statico (Render)",
    "github_repository":        "repo GitHub",
    "github_repository_file":   "file nel repo",
    "github_branch":            "branch GitHub",
}

UNKNOWN = object()  # sentinella: costo non in tabella


def friendly(rtype):
    return FRIENDLY.get(rtype, rtype)


def monthly_cost(rtype, after):
    """Ritorna (costo:int|UNKNOWN, plan_label:str|None)."""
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
        return f"gratis ({plan})" if plan else "gratis"
    return f"~${cost}/mese" + (f" ({plan})" if plan else "")


def color(s, c):
    codes = {"g": 32, "y": 33, "r": 31, "b": 34, "dim": 2, "bold": 1}
    if not sys.stdout.isatty():
        return s
    return f"\033[{codes[c]}m{s}\033[0m"


def render_group(title, icon, items, total_known, has_unknown):
    if not items:
        print(f"  {icon} {title}   " + color("niente", "dim"))
        return
    print(f"  {icon} {title}")
    for name_w, rtype, nm, cost_str in items:
        print(f"     • {friendly(rtype):<24} {nm:<26} {cost_str}")


def main():
    raw = sys.stdin.read() if len(sys.argv) < 2 else open(sys.argv[1]).read()
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        sys.exit("Input non è JSON Terraform valido (usa `terraform show -json ...`).")

    # --- Modalità PIANO (resource_changes) ---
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
            cost_str = fmt_cost(cost, plan)
            row = (friendly(rtype), rtype, nm, cost_str)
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
        print(color("📋 PIANO", "bold"))
        print()
        render_group("CREO     ", color("✅", "g"), creates, total, unknown)
        print()
        render_group("MODIFICO ", "✏️ ", updates, 0, False)
        render_group("DISTRUGGO", color("🔥", "r"), deletes, 0, False)
        print()
        print("  " + "─" * 48)
        if creates:
            approx = "~" if not unknown else "almeno ~"
            suffix = "  (alcune risorse a costo ignoto: stima parziale)" if unknown else ""
            print(f"  Costo stimato: {color(approx + '$' + str(total) + ' / mese', 'y')}"
                  f"     Risorse da creare: {len(creates)}{suffix}")
        if deletes:
            approx = "~" if not save_unknown else "almeno ~"
            print(f"  {color('💸 Risparmio stimato: ' + approx + '$' + str(save_total) + ' / mese', 'g')}")
            print(color("  Puoi spegnere tutto in sicurezza.", "dim"))
        print()
        return

    # --- Modalità INVENTARIO (stato corrente) ---
    resources = (data.get("values", {})
                     .get("root_module", {})
                     .get("resources", []))
    if not resources:
        print()
        print(color("📦 INVENTARIO", "bold") + " — nessuna risorsa accesa. "
              + color("Costo: $0/mese.", "g"))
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
    print(color("📦 ACCESO ORA", "bold"))
    print()
    for rtype, nm, cost_str in rows:
        print(f"     • {friendly(rtype):<24} {nm:<26} {cost_str}")
    print()
    print("  " + "─" * 48)
    approx = "~" if not unknown else "almeno ~"
    print(f"  Ti costa: {color(approx + '$' + str(total) + ' / mese', 'y')}"
          f"     Risorse accese: {len(rows)}")
    print(color("  → `terraform destroy` spegne tutto.", "dim"))
    print()


if __name__ == "__main__":
    main()
