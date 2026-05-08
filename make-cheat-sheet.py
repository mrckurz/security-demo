#!/usr/bin/env python3
"""
Generates cheat-sheet.pdf -- the lecturer's step-by-step walkthrough for the
security demo (trivy + grype).

Standalone: no external Python packages required. Hand-rolled PDF writer using
the built-in Helvetica / Helvetica-Bold / Courier base-14 fonts.

Run:
    python3 make-cheat-sheet.py
"""
from __future__ import annotations
import os, zlib

# --- page geometry (A4) ------------------------------------------------------
PAGE_W, PAGE_H = 595, 842
MARGIN_X = 50
MARGIN_TOP = 60
MARGIN_BOTTOM = 50
LINE_GAP = 4

# Approximate average character widths (in font units, 1000 = em).
# Helvetica avg ~ 500, Helvetica-Bold ~ 530, Courier fixed = 600.
AVG_CHAR_W_BODY = 0.50
AVG_CHAR_W_BOLD = 0.53
AVG_CHAR_W_MONO = 0.60

# --- low-level PDF helpers ---------------------------------------------------
def _escape(s: str) -> str:
    """Escape a literal string for the PDF (...) form."""
    return (s.replace("\\", "\\\\")
             .replace("(", "\\(")
             .replace(")", "\\)"))

# Map characters that are NOT in WinAnsi (cp1252) to ASCII equivalents.
# WinAnsi *does* include en/em dash, bullet, smart quotes, ellipsis, etc.,
# so we only need fallbacks for symbols outside cp1252.
_ASCII_FALLBACK = {
    "→": "->",   # →
    "←": "<-",   # ←
    "↔": "<->",  # ↔
    "⇒": "=>",   # ⇒
    "≈": "~=",   # ≈
    "≤": "<=",   # ≤
    "≥": ">=",   # ≥
    "≠": "!=",   # ≠
    "✓": "v",    # ✓
    "✗": "x",    # ✗
    "✕": "x",    # ✕
}

def _enc(s: str) -> str:
    """Make string safe for WinAnsi (cp1252) PDF font encoding."""
    for k, v in _ASCII_FALLBACK.items():
        s = s.replace(k, v)
    return s.encode("cp1252", "replace").decode("cp1252")

class PdfBuilder:
    def __init__(self):
        self.objects: list[bytes | None] = []   # 1-based outside; we store 0-indexed
        self.pages: list[int] = []
        # reserve fixed object slots so refs are stable
        self.catalog_id = self._reserve()       # 1
        self.pages_id = self._reserve()         # 2
        self.font_regular_id = self._reserve()  # 3
        self.font_bold_id = self._reserve()     # 4
        self.font_mono_id = self._reserve()     # 5
        self.font_oblique_id = self._reserve()  # 6
        self.resources_id = self._reserve()     # 7
        # current page state
        self._stream_lines: list[str] = []
        self._cursor_y = PAGE_H - MARGIN_TOP

    # ---- object table -------------------------------------------------------
    def _reserve(self) -> int:
        self.objects.append(None)
        return len(self.objects)

    def _set(self, obj_id: int, body: bytes) -> None:
        self.objects[obj_id - 1] = body

    # ---- page lifecycle -----------------------------------------------------
    def _ensure_space(self, needed: float) -> None:
        if self._cursor_y - needed < MARGIN_BOTTOM:
            self._finish_page()
            self._new_page()

    def _new_page(self) -> None:
        self._stream_lines = ["q"]
        self._cursor_y = PAGE_H - MARGIN_TOP

    def _finish_page(self) -> None:
        if not self._stream_lines:
            return
        self._stream_lines.append("Q")
        raw = "\n".join(self._stream_lines).encode("cp1252", "replace")
        compressed = zlib.compress(raw)
        stream_id = self._reserve()
        body = (f"<</Length {len(compressed)} /Filter /FlateDecode>>\nstream\n"
                .encode("latin-1") + compressed + b"\nendstream")
        self._set(stream_id, body)
        page_id = self._reserve()
        page_body = (
            f"<</Type /Page /Parent {self.pages_id} 0 R "
            f"/Resources {self.resources_id} 0 R "
            f"/MediaBox [0 0 {PAGE_W} {PAGE_H}] "
            f"/Contents {stream_id} 0 R>>"
        ).encode("latin-1")
        self._set(page_id, page_body)
        self.pages.append(page_id)
        self._stream_lines = []

    # ---- drawing primitives -------------------------------------------------
    def _draw_text(self, text: str, x: float, y: float, font_ref: str,
                   size: float, color=(0.0, 0.0, 0.0)) -> None:
        r, g, b = color
        self._stream_lines.append(f"{r:.3f} {g:.3f} {b:.3f} rg")
        self._stream_lines.append("BT")
        self._stream_lines.append(f"{font_ref} {size} Tf")
        self._stream_lines.append(f"{x:.2f} {y:.2f} Td")
        self._stream_lines.append(f"({_escape(_enc(text))}) Tj")
        self._stream_lines.append("ET")

    def _draw_rect(self, x, y, w, h, fill=(0.95, 0.95, 0.95)) -> None:
        r, g, b = fill
        self._stream_lines.append(f"{r:.3f} {g:.3f} {b:.3f} rg")
        self._stream_lines.append(f"{x:.2f} {y:.2f} {w:.2f} {h:.2f} re f")

    def _draw_line(self, x1, y1, x2, y2, color=(0.7, 0.7, 0.7), width=0.5):
        r, g, b = color
        self._stream_lines.append(f"{r:.3f} {g:.3f} {b:.3f} RG")
        self._stream_lines.append(f"{width:.2f} w")
        self._stream_lines.append(f"{x1:.2f} {y1:.2f} m {x2:.2f} {y2:.2f} l S")

    # ---- content helpers ----------------------------------------------------
    def _wrap(self, text: str, width: float, char_w_factor: float, size: float):
        max_chars = max(10, int(width / (size * char_w_factor)))
        lines, cur = [], ""
        for word in text.split():
            tentative = (cur + " " + word).strip()
            if len(tentative) <= max_chars:
                cur = tentative
            else:
                if cur:
                    lines.append(cur)
                # word longer than line: hard split
                while len(word) > max_chars:
                    lines.append(word[:max_chars])
                    word = word[max_chars:]
                cur = word
        if cur:
            lines.append(cur)
        return lines or [""]

    # ---- public API ---------------------------------------------------------
    def begin(self):
        self._new_page()

    def title(self, text: str, subtitle: str | None = None):
        size = 22
        self._ensure_space(size + 24)
        self._draw_text(text, MARGIN_X, self._cursor_y - size,
                        "/F2", size, color=(0.06, 0.22, 0.50))
        self._cursor_y -= size + 4
        if subtitle:
            self._draw_text(subtitle, MARGIN_X, self._cursor_y - 11,
                            "/F4", 11, color=(0.40, 0.40, 0.40))
            self._cursor_y -= 14
        # accent underline
        self._draw_line(MARGIN_X, self._cursor_y - 2,
                        PAGE_W - MARGIN_X, self._cursor_y - 2,
                        color=(0.06, 0.22, 0.50), width=1.5)
        self._cursor_y -= 14

    def h2(self, text: str):
        size = 13
        self._ensure_space(size + 14)
        self._cursor_y -= 6
        self._draw_text(text, MARGIN_X, self._cursor_y - size,
                        "/F2", size, color=(0.10, 0.10, 0.10))
        self._cursor_y -= size + 6
        self._draw_line(MARGIN_X, self._cursor_y + 2,
                        MARGIN_X + 60, self._cursor_y + 2,
                        color=(0.06, 0.22, 0.50), width=1.0)
        self._cursor_y -= 4

    def h3(self, text: str):
        size = 11
        self._ensure_space(size + 6)
        self._cursor_y -= 2
        self._draw_text(text, MARGIN_X, self._cursor_y - size,
                        "/F2", size, color=(0.20, 0.20, 0.20))
        self._cursor_y -= size + LINE_GAP

    def p(self, text: str, size: float = 10):
        avail = PAGE_W - 2 * MARGIN_X
        for line in self._wrap(text, avail, AVG_CHAR_W_BODY, size):
            self._ensure_space(size + LINE_GAP)
            self._draw_text(line, MARGIN_X, self._cursor_y - size,
                            "/F1", size)
            self._cursor_y -= size + LINE_GAP

    def small(self, text: str):
        self.p(text, size=9)

    def bullet(self, text: str, indent_lvl: int = 0):
        size = 10
        bullet_x = MARGIN_X + 12 + indent_lvl * 14
        text_x = bullet_x + 10
        avail = PAGE_W - MARGIN_X - text_x
        lines = self._wrap(text, avail, AVG_CHAR_W_BODY, size)
        self._ensure_space(size + LINE_GAP)
        # bullet marker
        self._draw_text("•", bullet_x, self._cursor_y - size, "/F1", size,
                        color=(0.06, 0.22, 0.50))
        # first line
        self._draw_text(lines[0], text_x, self._cursor_y - size, "/F1", size)
        self._cursor_y -= size + LINE_GAP
        for ln in lines[1:]:
            self._ensure_space(size + LINE_GAP)
            self._draw_text(ln, text_x, self._cursor_y - size, "/F1", size)
            self._cursor_y -= size + LINE_GAP

    def code(self, text: str):
        size = 9.5
        line_h = size + 3
        lines = text.splitlines() or [""]
        # box height
        box_h = line_h * len(lines) + 8
        self._ensure_space(box_h + 4)
        # background
        self._draw_rect(MARGIN_X, self._cursor_y - box_h,
                        PAGE_W - 2 * MARGIN_X, box_h,
                        fill=(0.96, 0.96, 0.94))
        # left border accent
        self._draw_rect(MARGIN_X, self._cursor_y - box_h,
                        2.5, box_h, fill=(0.06, 0.22, 0.50))
        y = self._cursor_y - 4 - size
        for ln in lines:
            self._draw_text(ln, MARGIN_X + 8, y, "/F3", size,
                            color=(0.10, 0.10, 0.10))
            y -= line_h
        self._cursor_y -= box_h + 4

    def callout(self, text: str, color=(0.93, 0.36, 0.20)):
        size = 10
        avail = PAGE_W - 2 * MARGIN_X - 16
        lines = self._wrap(text, avail, AVG_CHAR_W_BOLD, size)
        box_h = (size + LINE_GAP) * len(lines) + 8
        self._ensure_space(box_h + 4)
        self._draw_rect(MARGIN_X, self._cursor_y - box_h,
                        PAGE_W - 2 * MARGIN_X, box_h,
                        fill=(1.0, 0.97, 0.92))
        self._draw_rect(MARGIN_X, self._cursor_y - box_h,
                        2.5, box_h, fill=color)
        y = self._cursor_y - 4 - size
        for ln in lines:
            self._draw_text(ln, MARGIN_X + 10, y, "/F2", size,
                            color=(0.30, 0.10, 0.05))
            y -= size + LINE_GAP
        self._cursor_y -= box_h + 4

    def spacer(self, h: float = 6):
        self._cursor_y -= h

    def page_break(self):
        self._finish_page()
        self._new_page()

    # ---- finalize -----------------------------------------------------------
    def save(self, path: str):
        # Close last page
        self._finish_page()

        # Fixed objects -----------------------------------------------------
        self._set(self.catalog_id,
                  f"<</Type /Catalog /Pages {self.pages_id} 0 R>>".encode())
        kids = " ".join(f"{p} 0 R" for p in self.pages)
        self._set(self.pages_id,
                  (f"<</Type /Pages /Count {len(self.pages)} "
                   f"/Kids [{kids}]>>").encode())
        self._set(self.font_regular_id,
                  b"<</Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding>>")
        self._set(self.font_bold_id,
                  b"<</Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding>>")
        self._set(self.font_mono_id,
                  b"<</Type /Font /Subtype /Type1 /BaseFont /Courier /Encoding /WinAnsiEncoding>>")
        self._set(self.font_oblique_id,
                  b"<</Type /Font /Subtype /Type1 /BaseFont /Helvetica-Oblique /Encoding /WinAnsiEncoding>>")
        self._set(self.resources_id,
                  (f"<</Font <<"
                   f"/F1 {self.font_regular_id} 0 R "
                   f"/F2 {self.font_bold_id} 0 R "
                   f"/F3 {self.font_mono_id} 0 R "
                   f"/F4 {self.font_oblique_id} 0 R"
                   f">>>>").encode())

        # Build the file ----------------------------------------------------
        out = bytearray()
        out += b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n"
        offsets = [0]
        for i, body in enumerate(self.objects, start=1):
            offsets.append(len(out))
            out += f"{i} 0 obj\n".encode()
            out += body
            out += b"\nendobj\n"
        xref_pos = len(out)
        out += f"xref\n0 {len(self.objects) + 1}\n".encode()
        out += b"0000000000 65535 f \n"
        for off in offsets[1:]:
            out += f"{off:010d} 00000 n \n".encode()
        out += (f"trailer\n<</Size {len(self.objects) + 1} "
                f"/Root {self.catalog_id} 0 R>>\n").encode()
        out += f"startxref\n{xref_pos}\n%%EOF\n".encode()

        with open(path, "wb") as f:
            f.write(out)


# --- content -----------------------------------------------------------------
def build():
    pdf = PdfBuilder()
    pdf.begin()

    pdf.title("Security Demo — Trivy & Grype",
              "Lecturer's step-by-step walkthrough · target: 12–15 min")

    pdf.h2("0. Pre-flight (BEFORE the lecture)")
    pdf.bullet("Run once before class so trivy/grype DBs are warm:")
    pdf.code("trivy --version && trivy image --download-db-only\n"
             "grype version && grype db update\n"
             "docker pull python:3.9-alpine3.13   # base image, ~50 MB")
    pdf.bullet("cd into the demo directory:")
    pdf.code("cd 05_CD/security-demo/security-demo")
    pdf.bullet("Open two terminals side-by-side: left = commands, right = `tree -L 2`.")

    pdf.h2("Time budget")
    pdf.code("Step 1  Repo tour                    1 min\n"
             "Step 2  trivy fs (secrets/misconfig) 2 min\n"
             "Step 3  trivy config (Dockerfile+k8s) 3 min\n"
             "Step 4  docker build + trivy image    3 min\n"
             "Step 5  grype same image              2 min\n"
             "Step 6  Before/after secure version   3 min\n"
             "Wrap    CI integration teaser         1 min\n"
             "                                    -------\n"
             "                                    15 min")

    pdf.h2("Step 1 — Repo tour (1 min)")
    pdf.bullet("Show the file tree and call out the three attack surfaces we'll scan:")
    pdf.bullet("source code & deps  →  requirements.txt (vulnerable Flask 0.12.2)", indent_lvl=1)
    pdf.bullet("container image     →  Dockerfile (old base, runs as root, hard-coded token)", indent_lvl=1)
    pdf.bullet("infrastructure YAML →  k8s/my_tweet_app_k8s.yaml (no securityContext, plain-text secrets)", indent_lvl=1)
    pdf.bullet("Talking point: \"Three layers, three different scanners — but Trivy does all of them.\"")

    pdf.h2("Step 2 — Filesystem scan with Trivy (2 min)")
    pdf.code("make scan-fs\n# = trivy fs --scanners vuln,secret,misconfig .")
    pdf.bullet("Audience eye-catcher: the API_TOKEN env var in Dockerfile is flagged as a GitHub PAT.")
    pdf.bullet("Trivy can scan secrets, misconfigs and SBOM-derived vulns in one sweep — without building anything.")
    pdf.callout("Talking point: \"This step takes seconds and runs in pre-commit hooks. "
                "Catch problems before they hit the registry.\"")

    pdf.h2("Step 3 — IaC misconfiguration scan (3 min)")
    pdf.code("make scan-config\n# = trivy config .")
    pdf.bullet("Expected Dockerfile findings (highlight 2–3):")
    pdf.bullet("DS002  Image user should not be 'root'", indent_lvl=1)
    pdf.bullet("DS026  No HEALTHCHECK defined", indent_lvl=1)
    pdf.bullet("DS017  Specific package versions not pinned (apk/apt)", indent_lvl=1)
    pdf.bullet("Expected k8s findings (highlight 3–4):")
    pdf.bullet("KSV001 / KSV014 / KSV017  privilege & root issues", indent_lvl=1)
    pdf.bullet("KSV011 / KSV018  no CPU/memory limits or requests", indent_lvl=1)
    pdf.bullet("KSV116           plain-text env secret", indent_lvl=1)
    pdf.bullet("KSV013           image uses mutable :tag, no digest", indent_lvl=1)
    pdf.callout("Talking point: \"These findings exist BEFORE we even build the image — "
                "policy-as-code on plain YAML.\"")

    pdf.page_break()

    pdf.h2("Step 4 — Build image, scan with Trivy (3 min)")
    pdf.code("make build           # docker build -t my-tweet-app:demo .\n"
             "make scan-image      # = trivy image my-tweet-app:demo")
    pdf.bullet("Build is ~30s on cached layers. Talk through findings while it runs.")
    pdf.bullet("Trivy now reports two new categories:")
    pdf.bullet("OS package CVEs from Alpine 3.13 (apk-level)", indent_lvl=1)
    pdf.bullet("Python lib CVEs (Flask, Werkzeug, Jinja2, itsdangerous)", indent_lvl=1)
    pdf.bullet("Sort by severity: `--severity CRITICAL,HIGH` keeps the screen readable.")
    pdf.code("trivy image --severity CRITICAL,HIGH my-tweet-app:demo")

    pdf.h2("Step 5 — Same image, second opinion: Grype (2 min)")
    pdf.code("make scan-grype\n# = grype my-tweet-app:demo")
    pdf.bullet("Different DB (Anchore feed) → may surface CVEs Trivy missed and vice versa.")
    pdf.bullet("Grype output shows a clean `FIXED-IN` column — instant remediation guidance.")
    pdf.bullet("Compare row counts: Trivy ≈ X, Grype ≈ Y → \"defense in depth\".")
    pdf.callout("Talking point: \"Why two scanners? Coverage. Each vendor's DB has gaps. "
                "Running both in CI is cheap and catches more.\"")

    pdf.h2("Step 6 — Before / after: the hardened version (3 min)")
    pdf.code("diff Dockerfile Dockerfile.secure\n"
             "diff k8s/my_tweet_app_k8s.yaml k8s/my_tweet_app_k8s.secure.yaml")
    pdf.bullet("Walk the audience through 3 changes that move the needle:")
    pdf.bullet("Modern base image (python:3.12-alpine) → fewer OS CVEs", indent_lvl=1)
    pdf.bullet("Non-root USER + drop ALL capabilities + readOnlyRootFilesystem", indent_lvl=1)
    pdf.bullet("Pinned, modern Flask 3.x → almost all dep CVEs gone", indent_lvl=1)
    pdf.code("make scan-image-secure\nmake scan-grype-secure")
    pdf.bullet("Audience sees the finding count drop dramatically. Residual CVEs = base-image churn.")

    pdf.h2("Wrap-up — CI integration (1 min)")
    pdf.code("# .github/workflows/security.yml  (excerpt)\n"
             "- uses: aquasecurity/trivy-action@master\n"
             "  with: { image-ref: my-tweet-app:demo, format: sarif, output: trivy.sarif }\n"
             "- uses: anchore/scan-action@v3\n"
             "  with: { image: my-tweet-app:demo, severity-cutoff: high, fail-build: true }")
    pdf.bullet("Both upload SARIF — GitHub renders findings in the Security tab.")
    pdf.bullet("Add a quality gate: `--exit-code 1 --severity CRITICAL` blocks the pipeline.")

    pdf.page_break()

    pdf.h2("Reference card — Trivy")
    pdf.code("trivy fs --scanners vuln,secret,misconfig .   # local scan\n"
             "trivy config Dockerfile                        # IaC: Dockerfile only\n"
             "trivy config k8s/                              # IaC: k8s manifests\n"
             "trivy image my-tweet-app:demo                  # built image\n"
             "trivy image --severity CRITICAL,HIGH IMAGE     # filter\n"
             "trivy image --format sarif -o out.sarif IMAGE  # CI artifact\n"
             "trivy image --exit-code 1 --severity HIGH IMG  # fail the pipeline\n"
             "trivy sbom my-tweet-app:demo --format cyclonedx")

    pdf.h2("Reference card — Grype")
    pdf.code("grype my-tweet-app:demo                       # built image\n"
             "grype dir:.                                    # filesystem\n"
             "grype sbom:./sbom.json                         # SBOM input\n"
             "grype my-tweet-app:demo -o table               # default\n"
             "grype my-tweet-app:demo -o json > grype.json   # machine-readable\n"
             "grype my-tweet-app:demo --fail-on high         # gate")

    pdf.h2("Backup plan / FAQ")
    pdf.bullet("Build fails offline? Pre-pull `python:3.9-alpine3.13` and `python:3.12-alpine` before class.")
    pdf.bullet("Trivy DB stale? `trivy image --download-db-only` (requires internet, takes ~30s).")
    pdf.bullet("Grype DB stale? `grype db update`.")
    pdf.bullet("\"Why does the secure image still show CVEs?\" → base-image OS packages drift; "
               "the answer is regular rebuilds + Dependabot, not a one-off scan.")
    pdf.bullet("\"How does this scale?\" → centralized scanning with Harbor / GHCR + signed images (cosign).")

    pdf.h2("Files in this demo")
    pdf.code("Dockerfile               # vulnerable\n"
             "Dockerfile.secure        # hardened\n"
             "requirements.txt         # Flask 0.12.2 etc. (CVE-rich)\n"
             "requirements.secure.txt  # Flask 3.x\n"
             "k8s/my_tweet_app_k8s.yaml         # vulnerable manifest\n"
             "k8s/my_tweet_app_k8s.secure.yaml  # hardened manifest\n"
             "Makefile                 # demo shortcuts\n"
             "README.md                # student-facing description")

    pdf.spacer(10)
    pdf.small("FH-Prof. DI Dr. Marc Kurz · Continuous Delivery in Agile Software Development (Master)")

    out_path = os.path.join(os.path.dirname(__file__) or ".", "cheat-sheet.pdf")
    pdf.save(out_path)
    print(f"wrote {out_path}")


if __name__ == "__main__":
    build()
