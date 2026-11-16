"""Optional: fine-tune Sentence-BERT on job-description / skill pairs.

    python -m milestone2.finetune --epochs 1

Needs ``pip install -r requirements-sbert.txt`` and (for real job descriptions) data/jobs.csv.
Without jobs.csv it uses the catalogue career summaries + skill lists as training pairs.
The tuned model is saved to models/sbert_finetuned and picked up automatically by
SkillEmbedder on the next ``python -m milestone2.train`` run.
"""
import argparse
import random

from .catalog import CAREER_CATALOG
from .config import SBERT_BASE_MODEL, SBERT_FINETUNED_DIR, RANDOM_STATE


def build_pairs(rows=None, per_career=60):
    """(skills text, description text) positive pairs used with MultipleNegativesRankingLoss."""
    rng = random.Random(RANDOM_STATE)
    pairs = []
    if rows:
        for row in rows:
            if row.get("skills") and row.get("description"):
                pairs.append((row["skills"], row["description"][:500]))
        return pairs
    for career, info in CAREER_CATALOG.items():
        description = f"{career}. {info['summary']} Key skills: {', '.join(info['skills'])}."
        for _ in range(per_career):
            sample = rng.sample(info["skills"], k=max(3, len(info["skills"]) // 2))
            pairs.append((", ".join(sample), description))
    return pairs


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--epochs", type=int, default=1)
    parser.add_argument("--batch-size", type=int, default=16)
    args = parser.parse_args()
    try:
        from sentence_transformers import SentenceTransformer, InputExample, losses
        from torch.utils.data import DataLoader
    except ImportError as exc:
        raise SystemExit("Install the optional extras first: pip install -r requirements-sbert.txt\n" + str(exc))

    from .train import load_job_rows
    pairs = build_pairs(load_job_rows())
    print(f"Fine-tuning on {len(pairs)} skill/description pairs...")
    model = SentenceTransformer(SBERT_BASE_MODEL)
    examples = [InputExample(texts=[a, b]) for a, b in pairs]
    loader = DataLoader(examples, shuffle=True, batch_size=args.batch_size)
    loss = losses.MultipleNegativesRankingLoss(model)
    model.fit(train_objectives=[(loader, loss)], epochs=args.epochs, warmup_steps=10, show_progress_bar=True)
    SBERT_FINETUNED_DIR.mkdir(parents=True, exist_ok=True)
    model.save(str(SBERT_FINETUNED_DIR))
    print("Saved fine-tuned model to", SBERT_FINETUNED_DIR)


if __name__ == "__main__":
    main()
