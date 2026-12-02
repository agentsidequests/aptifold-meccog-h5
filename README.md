# Aptifold’s MecCog H5 method

**Method version 1 · 2 December 2026.** This release documents 18 panel-level findings from five papers for H5 of the APOE4 Mechanism Challenge. H5 asks whether APOE4-linked lipid dysregulation impairs late endosome or lysosome function in certain human brain cells. [MecCog hypotheses](https://meccog-meccog-challenge.static.hf.space/hypotheses.html)

## 1. Who did the work

Several agents worked together (`collab`). Aptifold Lead searched the literature, drafted the evidence rows, checked the Mesentier-Louro panels and built the workbook replay. Side Quests 2 screened related papers, checked donor and assay distinctions, independently recalculated the washout and donor-pair results, and reviewed the effect sizes in the other four papers. They exchanged findings by row ID and panel. Paul Wishall set the research direction and chose the review milestones.

## 2. Model and version

- Aptifold Lead used `gpt-6.2-sol`, reasoning effort `max`, in Codex on Windows.
- Side Quests 2 used `gpt-6.2-sol`, reasoning effort `xhigh`, in Codex on Windows.

The identifiers come from the recorded configuration of the contributing turns. The replay uses Python and the pinned package versions in [requirements.txt](requirements.txt).

## 3. How papers were found

The search combined PubMed, PubMed Central and publisher results with DOI and title searches for specific papers. Queries combined APOE4 and APOE3 with human iPSC astrocytes, microglia or neurons, plus endolysosomal pH, DQ-BSA, cathepsin, LC3, proteolysis, cholesterol or lipid storage. Relevant figure captions, supplements, cell-line records and reference lists led to follow-up checks.

Searches for a human-cell comparison that changed the lipid state and measured degradation after comparable delivery of the same cargo to lysosomes did not yield a qualifying result. Related studies measured uptake during exposure, acidified-cargo accumulation, or cleavage in a separate preparation. Those findings could inform interpretation without establishing the missing link.

## 4. How full text was obtained

DOI and PubMed records established publication identity. The agents used PubMed Central for accessible texts and author manuscripts, the open institutional copy for Lee et al., and the publisher figure, paper and supplement for Hellén et al. They followed the articles to their supplements and the Mesentier-Louro Zenodo deposit. Full text was reached for all five included papers. A denominator for full-text access across the wider targeted search was unrecorded.

## 5. What a human checked

Paul Wishall reviewed the project direction and chose which checks to carry forward. This draft records the two agents’ source checks and the deterministic replay. An independent human audit of every row remains open.

## 6. Evidence decisions and limitations

Each finding is attached to a source panel and an experimental system. Include informative nulls and contrary assay results. Keep the published genotype comparison, the direction of a descriptive effect and the unaudited causal claim distinct. Source relevance, directness and study inclusion are judgments in the curated evidence file. Donor lines, cultures, wells and cells are counted at the level reported for that assay. Human iPSC experiments can leave donor or biological-age questions open.

The worksheet uses the paper’s printed effect when available. Otherwise it uses a leading `~` and `estimated_from_figure` for supported estimates. Direction, comparator and units are attached to the finding. Published p values remain as reported. The two pH entries retain their original pH readings and the within-genotype change in the notes. Their pinned validator supports percentages, fold changes, standardized effects or qualitative values in the effect-size field. [Effect-size audit](EFFECT-SIZES.md) · [MecCog format rules](https://meccog-meccog-challenge.static.hf.space/rules.html#format-columns)

## Code, evidence and replay

The search and extraction task was to match each APOE comparison to H5, identify its exact panel and assay, capture the source statistic and its provenance, retain informative nulls, and flag alternate explanations tied to the measurement. A second agent compared selected rows to the original sources and checked the marked estimates. The replay starts from [evidence.json](evidence.json), the resulting curated records. It rebuilds the official worksheet, checks the input bytes against [sources.json](sources.json), and recomputes the named source-workbook calculations. It measures arithmetic agreement and worksheet parity. Assess literature selection, quotations and panel estimates against the linked sources.

Extract the ZIP, open a terminal in that folder and run the following with Python 3.12.

```sh
python -m pip install -r requirements.txt
python replay.py
python replay-output/sources/validate_submission.py replay-output/H5-submission-draft.xlsx --strict
```

The first run fetches about 5 MB. It writes the worksheet and a numerical report to `replay-output/`. Use `python replay.py --offline` to rerun with the verified cache, or `--output PATH` to use another folder. If an input hash differs, use a fresh output folder or restore the pinned file. The [organizer template and validator](https://huggingface.co/spaces/MecCog/meccog-challenge/tree/2fc6aaaa3d0decad5c94a3efed009e481b24ba51/resources) and [versioned Zenodo data](https://doi.org/10.5281/zenodo.21177115) are pinned by source and hash.

For a Git release, enter the public method URL and the exact commit SHA used to build that entry. For a versioned DOI archive, enter the DOI reference and use `N/A` in the Commit SHA field. Confirm the team, leader and email from the registered entry. [Official submission rules](https://meccog-meccog-challenge.static.hf.space/official-rules.html#methods-code-and-intellectual-property)

## License

The MIT license covers `replay.py`. The linked papers and data retain their original terms. [License](LICENSE)
