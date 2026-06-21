# dwz_plan — `terraform plan` in linguaggio umano

## Il problema

`terraform plan` ti sputa 200 righe di HCL. Due domande a cui **non** risponde,
e che sono le uniche che contano per chi paga:

1. *Cosa sto per creare, in parole?*
2. *Quanto mi costa — e quanto risparmio se lo spengo?*

## La trasformazione

Prendi questo:

```bash
terraform plan -out plan.bin && terraform show -json plan.bin | python3 dwz_plan.py
```

e ottieni questo:

```
📋 PIANO

  ✅ CREO
     • repo GitHub              my-app                     gratis
     • file nel repo            package.json               gratis
     • file nel repo            index.js                   gratis
     • Postgres (Render)        my-app-db                  ~$19/mese (basic_1gb)
     • web service (Render)     my-app-web                 ~$7/mese (starter)

  ✏️  MODIFICO    niente
  🔥 DISTRUGGO   niente

  ────────────────────────────────────────────────
  Costo stimato: ~$26 / mese     Risorse da creare: 5
```

**Una riga di output vale più di mezza pagina di HCL.**

## La frase che chiude il cerchio (teardown)

Quando il piano è un `terraform plan -destroy`, il messaggio cambia da "quanto
costa" a "quanto risparmi" — il punto psicologico del prodotto:

```
  🔥 DISTRUGGO
     • Postgres (Render)        my-app-db                  ~$19/mese (basic_1gb)
     • web service (Render)     my-app-web                 ~$7/mese (starter)

  ────────────────────────────────────────────────
  💸 Risparmio stimato: ~$26 / mese
  Puoi spegnere tutto in sicurezza.
```

## Inventario — cosa è acceso ORA

Legge solo lo stato locale, nessuna credenziale, nessuna chiamata:

```bash
terraform show -json | python3 dwz_plan.py
```

```
📦 ACCESO ORA
     • web service (Render)     my-app-web                 ~$7/mese (starter)
     • Postgres (Render)        my-app-db                  ~$19/mese (basic_1gb)

  ────────────────────────────────────────────────
  Ti costa: ~$26 / mese     Risorse accese: 2
  → `terraform destroy` spegne tutto.
```

(Se non c'è nulla acceso: `nessuna risorsa accesa. Costo: $0/mese.`)

## Come si usa

```bash
# da un piano salvato
terraform plan -out plan.bin
terraform show -json plan.bin | python3 dwz_plan.py

# da un file JSON già pronto
python3 dwz_plan.py sample-plan.json

# inventario dello stato corrente
terraform show -json | python3 dwz_plan.py
```

Nessuna dipendenza oltre Python 3. Provalo subito con `sample-plan.json`.

## Onestà sui numeri

I costi sono **stime** da una tabella prezzi interna (piani Render/GitHub noti),
non un preventivo. Risorse con un piano fuori tabella sono marcate `?` e la stima
diventa "almeno ~$X". Niente prezzi dinamici, niente multi-cloud: per ora copre
il blueprint GitHub + Render.

## Cosa NON è (di proposito)

Non è una GUI, un SaaS, una dashboard, un login. È uno script che fa **una cosa
sola**: rendere un piano Terraform leggibile e costato. Il resto si costruisce
solo se qualcuno chiede "dove lo scarico?".
