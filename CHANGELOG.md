# Changelog

## v0.1.0

- Specification: propose-only, shadow-tested agent learning loop
  (`SPEC.md`), JSON Schemas, Markdown templates, synthetic examples.
- Minimal reference CLI (Python stdlib only): `init`, `propose`,
  `queue add`, `list`, `show`, `shadow list`, `shadow checklist`,
  `validate`. Console scripts: `agent-learning-loop`, `lloop`.
- Worked end-to-end example with a fake agent
  (`docs/example-walkthrough.md`).
- Unit tests (stdlib `unittest`) and GitHub Actions CI
  (Python 3.10-3.13).
