"""Extend the Märtens & Yau comparison: penalty strength, multipliers that adapt (MDMM-style), and recovery on synthetic data.

Own training loop, because the multipliers must be updated inside the loop. Everything else
(data, baseline, residual loss, model, metrics) is the repository's own.

    PYTHONPATH=src python related-work/martens-yau-2020-neural-decomposition/run_extended.py \
        --mode frn --out related-work/martens-yau-2020-neural-decomposition/results/extended_frn.json
"""

from __future__ import annotations

import argparse
import copy
import json
import time
from pathlib import Path

import numpy as np
import torch

from decoupled_ts.component_analysis import component_constraint_metrics
from decoupled_ts.residual_experiments import (COMPONENT_KEYS, cancellation_ratio, component_recovery_metrics,
                                               future_holdout_metrics, make_residual_model, predict_residuals,
                                               residual_batch, residual_loss)
from decoupled_ts.retail_data import build_retail_data
from decoupled_ts.train import make_loader, resolve_device

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def constraints(out: dict[str, torch.Tensor]) -> torch.Tensor:
    """Squared marginal means that the integral-zero constraints ask to vanish (4 terms)."""
    return torch.stack([
        out["day_component"].mean(dim=1).square().mean(),
        out["hour_component"].mean(dim=2).square().mean(),
        out["interaction_component"].mean(dim=1).square().mean(),
        out["interaction_component"].mean(dim=2).square().mean(),
    ])


def run(config: dict, variant: dict, seed: int, bundle, device, epochs: int, patience: int) -> dict:
    torch.manual_seed(seed)
    np.random.seed(seed)
    model_variant = {"name": variant["name"], "type": "output_decomposition",
                     "center_components": variant["center"], "use_interaction": True}
    model = make_residual_model(config, model_variant, bundle.input_dim, bundle.days, bundle.hours).to(device)
    tc = config["train"]
    optimizer = torch.optim.AdamW(model.parameters(), lr=tc["lr"], weight_decay=tc["weight_decay"])
    train_loader, valid_loader, test_loader = (make_loader(d, config, shuffle=s) for d, s in
                                               ((bundle.train, True), (bundle.valid, False), (bundle.test, False)))
    mu = torch.zeros(4, device=device)
    eta, penalty = float(variant.get("eta", 0.0)), float(variant["penalty"])
    best, best_state, best_epoch, stale = float("inf"), None, 0, 0
    for epoch in range(1, epochs + 1):
        model.train()
        for batch in train_loader:
            batch = {k: v.to(device) for k, v in batch.items()}
            rb = residual_batch(batch, config)
            out = model(rb["x"], rb["mask"])
            loss = residual_loss(out, rb, config)["loss"]
            if penalty > 0 or variant["mdmm"]:
                c = constraints(out)
                loss = loss + penalty * c.sum() + (mu * c).sum()
            optimizer.zero_grad(set_to_none=True)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), tc["grad_clip"])
            optimizer.step()
            if variant["mdmm"]:  # dual ascent: a multiplier grows while its constraint is violated
                mu = mu + eta * c.detach()
        model.eval()
        total = count = 0.0
        with torch.no_grad():
            for batch in valid_loader:
                batch = {k: v.to(device) for k, v in batch.items()}
                rb = residual_batch(batch, config)
                out = model(rb["x"], rb["mask"])
                total += float((torch.abs(out["residual_hat"] - rb["residual"]) * rb["observed"]).sum())
                count += float(rb["observed"].sum())
        score = total / max(count, 1.0)
        if score < best:
            best, best_state, best_epoch, stale = score, copy.deepcopy(model.state_dict()), epoch, 0
        else:
            stale += 1
            if stale >= patience:
                break
    model.load_state_dict(best_state)
    arrays = predict_residuals(model, test_loader, config, device)
    result = {"seed": seed, "variant": variant["name"], "valid_mae": best, "best_epoch": best_epoch,
              "epochs_run": epoch, "mu": [float(x) for x in mu.cpu()]}
    result.update(component_constraint_metrics({k: arrays[k] for k in (*COMPONENT_KEYS, "observed")}))
    result["cancellation_ratio"] = cancellation_ratio(arrays)["ratio"]
    result.update(future_holdout_metrics(arrays))
    result.update(component_recovery_metrics(arrays))
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", required=True, choices=["frn", "synthetic"])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--seeds", type=int, nargs="*")
    parser.add_argument("--epochs", type=int)
    parser.add_argument("--only")
    args = parser.parse_args()
    spec = json.loads((HERE / "config_extended.json").read_text())
    mode = spec[args.mode]
    config = json.loads((ROOT / mode["source_config"]).read_text())
    config["train"].update(num_workers=0, pin_memory=False)
    device = resolve_device("auto")
    names = spec["frn_variants" if args.mode == "frn" else "synthetic_variants"]
    variants = [v for v in spec["variants"] if v["name"] in names and (not args.only or args.only in v["name"])]
    epochs = args.epochs or mode["epochs"]
    results: list[dict] = []
    bundle = build_retail_data(config) if args.mode == "frn" else None
    for seed in args.seeds or mode["seeds"]:
        if args.mode == "synthetic":
            config["seed"] = seed  # the synthetic series depend on the seed
            config["residual"]["target"] = "noisy_true_residual"
            bundle = build_retail_data(config)
        for variant in variants:
            start = time.time()
            res = run(config, variant, seed, bundle, device, epochs, mode["patience"])
            results.append(res)
            key = "future_corrected_cell_mae" if args.mode == "frn" else "component_total_true_residual_mae"
            print(f"seed {seed} {variant['name']:<15} {key} {res[key]:.5f} ep {res['best_epoch']} mu {np.round(res['mu'], 2)} ({time.time() - start:.0f}s)", flush=True)
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()
