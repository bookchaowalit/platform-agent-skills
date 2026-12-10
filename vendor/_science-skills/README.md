# Science Skills (vendored)

Source: https://github.com/google-deepmind/science-skills, v1.4.0, commit 370f8f3.
Copied unchanged, except the local changes listed under "Local changes" below. Each skill folder is named after the `name:` in its SKILL.md (upstream folders use underscores).
Licences: LICENSE (Apache 2.0) and SKILL_LICENSES.md (third-party data terms), copied from upstream.

Most skills run their scripts with `uv` (the `uv` skill installs it on first use). Some need an API key in `~/.env`; the `credentials` skill explains how without printing the key.

To update: replace these folders with a newer upstream release and change the version here and in NOTICE, then re-apply the local changes below.

## Local changes

- `predictingthepast/SKILL.md`: the HTML preview server binds to `127.0.0.1` (upstream: `0.0.0.0`) and the dashboard is written to a folder of its own (`mktemp -d`) instead of `/tmp`, so the preview does not share `/tmp` with the network. `tests/vendor_preview_bind_test.py` checks that no vendored skill binds a preview server to all interfaces.

## Skills

- `alphafold-database-fetch-and-analyze`
- `alphagenome-atlas-website-links`
- `alphagenome-single-variant-analysis`
- `alphagenome-variant-impact-score`
- `chembl-database`
- `clinical-trials-database`
- `clinvar-database`
- `credentials`
- `dbsnp-database`
- `embl-ebi-ols`
- `encode-ccres-database`
- `ensembl-database`
- `foldseek-structural-search`
- `gnomad-database`
- `gtex-database`
- `human-protein-atlas-database`
- `interpro-database`
- `jaspar-database`
- `literature-search-arxiv`
- `literature-search-biorxiv`
- `literature-search-europepmc`
- `literature-search-openalex`
- `ncbi-sequence-fetch`
- `openfda-database`
- `opentargets-database`
- `pdb-database`
- `predictingthepast`
- `protein-sequence-msa`
- `protein-sequence-similarity-search`
- `pubchem-database`
- `pubmed-database`
- `pymol`
- `quickgo-database`
- `reactome-database`
- `string-database`
- `ucsc-conservation-and-tfbs`
- `unibind-database`
- `uniprot-database`
- `uv`
- `workflow-skill-creator`
