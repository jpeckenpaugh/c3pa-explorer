# C3PA Explorer

[![LIVIVE - interactive project showcase](docs/assets/livive-banner-728x90.svg)](https://www.livive.net/#project=c3pa-explorer)

**Live demo:** [c3pa.livive.net](https://c3pa.livive.net/) · **Project page:** [livive.net / C3PA Explorer](https://www.livive.net/#project=c3pa-explorer) · **GitHub Pages:** [jpeckenpaugh.github.io/c3pa-explorer](https://jpeckenpaugh.github.io/c3pa-explorer/)

<p>
  <a href="https://c3pa.livive.net/">
    <img src="demos/latest/demo.gif" alt="30-second C3PA Explorer demo: dashboard, snapshot audit, document browser, annotation provenance, and export slicer" width="728">
  </a>
</p>
<p><sub>30-second demo · <a href="https://c3pa.livive.net/">Live demo</a> · <a href="https://www.livive.net/#project=c3pa-explorer">LIVIVE project page</a></sub></p>

[![CI and Deploy to Pages](https://github.com/jpeckenpaugh/c3pa-explorer/actions/workflows/pages.yml/badge.svg)](https://github.com/jpeckenpaugh/c3pa-explorer/actions/workflows/pages.yml)

A proof-of-concept web app for exploring the [C3PA dataset](https://github.com/MaazBinMusa/C3PA_Dataset) (400 expert-annotated CCPA/CPRA privacy policies). It lets you inspect both **source** annotations (verbatim annotator spans) and **derived** text units (deterministically extracted sentences/fragments with auditable annotation alignment).

## Quick start

```bash
# FastAPI edition (local backend + SPA)
./scripts/install.sh
./scripts/run.sh          # http://localhost:8765

# Browser-only static edition
python3 tools/serve.py    # http://127.0.0.1:8011
```

The browser edition also runs on GitHub Pages and loads a hash-verified snapshot in-browser (sql.js/WASM). For Docker/Make commands, tests, and environment variables, see [docs/development.md](docs/development.md).

## Documentation

- [Overview](docs/overview.md) — what the app does, data layers, runtimes, and repo layout
- [Development](docs/development.md) — setup, tests, Docker/Make, env vars, CI notes
- [Snapshot & trust model](docs/snapshot.md) — published snapshot, hashes, rebuild/verification
- [Extraction logic](docs/extraction_logic.md) — deterministic extraction/alignment rules
- [Export API](docs/export_api.md) — export fields, splits, ZIP layout

## License / credit

Code is open source. Data and annotations remain under the C3PA dataset's terms; cite the C3PA paper (EMNLP 2024) if you use derived data:

> Musa, M. B., Winston, S. M., Allen, G., Schiller, J., Moore, K., Quick, S., Melvin, J., Srinivasan, P., Diamantis, M. E., Nithyanand, R. (2024). *C3PA: An Open Dataset of Expert-Annotated and Regulation-Aware Privacy Policies to Enable Scalable Regulatory Compliance Audits.* EMNLP 2024.

-----

[![Mapped by AI-Atlas](https://getaiatlas.com/api/badge/jpeckenpaugh/c3pa-explorer)](https://getaiatlas.com/projects/jpeckenpaugh/c3pa-explorer)
