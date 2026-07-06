# DMAD Steganalysis Lite

This is a sanitized, minimal implementation of a disagreement-aware multi-agent
arbitration idea for text steganalysis.

The full research system uses LoRA-tuned Qwen expert models, controlled
auxiliary experts, debate/reason features, and a domain-calibrated MLP judge.
This lite repository only keeps the public-safe method skeleton:

```text
LoRA expert pre-generation
-> controlled auxiliary experts
-> vote-shape diagnosis
-> BaseExpert-first conservative arbitration
-> tie-only MLP judge
```

No model weights, LoRA adapters, real datasets, private prompts, full experiment
JSON files, or unpublished training logs are included.

## Core Idea

Four experts provide initial judgments:

- `BaseExpert`: the strong LoRA expert used as the default anchor.
- `CoverAgg`: an auxiliary expert biased toward cover.
- `CoverMild`: a milder cover-biased expert.
- `StegoAgg`: an auxiliary expert biased toward stego.

Their round-0 labels are grouped into three vote shapes:

- `all_agree`: 4-0 agreement, usually trusted directly.
- `split_3_1`: non-tied majority, handled by majority voting.
- `split_2_2`: tied disagreement, routed to a domain-calibrated tie judge.

This avoids letting an MLP override every sample. The MLP is used only where
the expert ensemble exposes real disagreement.

## Toy Run

```bash
python scripts/run_toy_pipeline.py
```

Expected output includes per-shape counts and toy accuracy. The included
`ToyTieJudge` is only a deterministic placeholder for the trained MLP used in
the full project.

## Public-Safe Research Highlights

- LoRA teacher models reached strong F1 scores on multiple social-text
  steganalysis settings, including Movie-AC 0.9701, News-AC 0.9895, and
  Tweet-AC 0.9240.
- On a difficult Twitter/VLC/5bpw setting, a rule-majority plus Twitter-domain
  tie MLP strategy reached about 0.8848 overall accuracy, with about 0.7325
  accuracy on tied samples.
- Cross-domain MLPs should be interpreted carefully. The intended method is
  domain/dev-calibrated fusion, not a universal full-sample override.

## Repository Scope

This lite version is designed for portfolio and method demonstration before
paper release. It is not a full reproduction package.

