# Pipeline Notes

This lite version exposes the method skeleton without private assets.

## 1. Strong LoRA Expert

The full system starts from a Qwen-based LoRA expert. It provides the anchor
judgment and prevents the downstream judge from replacing a strong baseline
unnecessarily.

## 2. Controlled Expert Diversity

Auxiliary experts are generated with controlled cover/stego tendencies. The
goal is not to blindly trust all agents, but to create structured disagreement
that can reveal difficult samples.

## 3. Vote Shape Diagnosis

Round-0 expert votes are converted into:

- `all_agree`
- `split_3_1`
- `split_2_2`

This simple structure is the routing signal for arbitration.

## 4. Conservative Arbitration

The final rule is intentionally conservative:

```text
all_agree or split_3_1 -> round0 majority
split_2_2              -> domain-calibrated tie MLP
fallback               -> BaseExpert
```

The important idea is disagreement-aware use of the learned judge. The MLP is
not treated as a universal replacement for the LoRA expert.

## 5. Full-System Components Not Included

- LoRA adapters and trained MLP checkpoints
- Real datasets and full output JSON files
- Private prompts and debate logs
- AutoDL execution scripts
- Paper draft material

