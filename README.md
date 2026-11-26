# Security Demo — Trivy & Grype

Eine bewusst **unsichere** kleine Flask-App. Wir nutzen sie, um zu zeigen,
wie man Container-Images, Dockerfiles und Kubernetes-Manifeste auf
Schwachstellen und Fehlkonfigurationen scannt.

> Alles in diesem Repo (Image, Dockerfile, k8s YAML, hard-coded Secrets) ist
> **mit Absicht kaputt**. Bitte nicht in echten Projekten so übernehmen.

## Was wird hier gezeigt?

Drei Ebenen, die im echten Leben angegriffen werden — und drei Scans dazu:

| Ebene | Datei | Tool | Was es findet |
|---|---|---|---|
| Code & Dependencies | `requirements.txt` | `trivy fs` | bekannte CVEs in Bibliotheken, Secrets im Quelltext |
| Container-Image | `Dockerfile` | `trivy image`, `grype` | CVEs in OS-Paketen + Python-Libs des fertigen Images |
| Infrastruktur (IaC) | `k8s/*.yaml`, `Dockerfile` | `trivy config` | Best-Practice-Verstöße (root, fehlende Limits, …) |

## Voraussetzungen

```bash
brew install trivy grype
docker --version
```

## Ablauf der Demo

```bash
# 1. Filesystem-Scan: Secrets + IaC + verwundbare Deps in einem Aufwasch
make scan-fs

# 2. Reine IaC-Scans: Dockerfile + k8s/
make scan-config

# 3. Image bauen
make build

# 4. Image-Scan mit Trivy (CVEs in OS + Python-Libs)
make scan-image

# 5. Gleiches Image, anderer Scanner: Grype
make scan-grype

# 6. Optional: Vorher/Nachher mit der gehärteten Version
make scan-image-secure
make scan-grype-secure
```

`make help` zeigt alle Targets.

## Worauf Sie in der Ausgabe achten sollten

- **Secrets:** Trivy meldet im `Dockerfile` ein `API_TOKEN` (gefälschter
  GitHub-PAT) — *niemals* Secrets als ENV oder im Image hardcoden.
- **IaC-Findings:** im k8s-Manifest fehlen `runAsNonRoot`,
  `readOnlyRootFilesystem`, Resource-Limits, Probes — Trivy erklärt jeden Treffer
  mit einer KSV-ID (z. B. `KSV001`, `KSV014`).
- **CVEs:** das Image enthält uralte Flask/Werkzeug/Jinja2-Versionen mit
  vielen CRITICAL/HIGH-Treffern. `grype` zeigt zusätzlich eine **FIXED-IN**-Spalte.
- **Trivy vs. Grype:** beide nutzen unterschiedliche Vulnerability-DBs. Es gibt
  Findings, die nur eines der beiden Tools sieht — deshalb in CI gerne beide.

## Aufgaben (zum Selbermachen)

1. Vergleichen Sie `Dockerfile` und `Dockerfile.secure`. Welche drei Änderungen halten
   Sie für am wirkungsvollsten?
2. Lassen Sie `make scan-image-secure` laufen. Welche Findings bleiben übrig und warum?
3. Schreiben Sie einen GitHub-Actions-Job, der Trivy beim Push laufen lässt und das
   Build bei `--severity CRITICAL` aborted (Hint: `--exit-code 1`).
4. Tauschen Sie in `requirements.txt` `Flask==0.12.2` gegen die aktuelle Version aus
   und scannen Sie erneut. Wie viele CVEs verschwinden?

## Aufräumen

```bash
make clean
```

---

*FH-Prof. DI Dr. Marc Kurz · Continuous Delivery in Agile Software Development (Master)*
