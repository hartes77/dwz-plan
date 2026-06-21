# dwz_plan — `terraform plan` in plain English

`terraform plan` tells you *what HCL changed*. It doesn't answer the two
questions that actually matter to whoever pays the bill:

1. **What am I about to create — in words?**
2. **How much does it cost, and how much do I save if I tear it down?**

`dwz_plan` turns the plan into exactly that.

![dwz_plan output](docs/screenshot.png)

## Before → after

```bash
terraform plan -out plan.bin && terraform show -json plan.bin | python3 dwz_plan.py
```

```
📋 PLAN

  ✅ CREATE
     • GitHub repo            my-app                     free
     • file in repo           package.json               free
     • file in repo           index.js                   free
     • Postgres (Render)      my-app-db                  ~$19/mo (basic_1gb)
     • web service (Render)   my-app-web                 ~$7/mo (starter)

  ✏️  CHANGE    nothing
  🔥 DESTROY   nothing

  ────────────────────────────────────────────────
  Estimated cost: ~$26 / month     Resources to create: 5
```

One line of output instead of half a page of HCL.

## The teardown message

On a `terraform plan -destroy`, the message flips from "what it costs" to
"what you save" — the part that lets you switch things off without fear:

```
  🔥 DESTROY
     • Postgres (Render)      my-app-db                  ~$19/mo (basic_1gb)
     • web service (Render)   my-app-web                 ~$7/mo (starter)

  ────────────────────────────────────────────────
  💸 Estimated savings: ~$26 / month
  You can tear it all down safely.
```

## Inventory — what's running NOW

Reads local state only. No credentials, no API calls:

```bash
terraform show -json | python3 dwz_plan.py
```

```
📦 RUNNING NOW
     • web service (Render)   my-app-web                 ~$7/mo (starter)
     • Postgres (Render)      my-app-db                  ~$19/mo (basic_1gb)

  ────────────────────────────────────────────────
  Costs you: ~$26 / month     Resources running: 2
  → `terraform destroy` tears it all down.
```

(Nothing running? → `nothing running. Cost: $0/month.`)

## Usage

```bash
# from a saved plan
terraform plan -out plan.bin
terraform show -json plan.bin | python3 dwz_plan.py

# from a ready-made JSON file
python3 dwz_plan.py sample-plan.json

# inventory of the current state
terraform show -json | python3 dwz_plan.py
```

No dependencies beyond Python 3. Try it right now with `sample-plan.json`.

## Honest about the numbers

Costs are **estimates** from a small built-in price table (known Render/GitHub
plans), not a quote. Resources whose plan isn't in the table are marked `?` and
the total becomes "at least ~$X". The price table lives at the top of
`dwz_plan.py` — **PRs to extend it are welcome.**

## What it isn't (on purpose)

Not a GUI, a SaaS, a dashboard, a login. It does **one thing**: make a Terraform
plan readable and costed. Today it covers the GitHub + Render blueprint.

## License

[MIT](./LICENSE)
