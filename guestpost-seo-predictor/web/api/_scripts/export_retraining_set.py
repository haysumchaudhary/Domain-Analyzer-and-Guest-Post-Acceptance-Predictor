"""Export human-corrected feedback rows (Query 4) to close the ML loop."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd
from sqlalchemy import text

API_DIR = Path(__file__).resolve().parent.parent / "_lib"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from database import engine  # noqa: E402

QUERY_RETRAINING = text(
    """
    SELECT
        p.title,
        p.niche,
        p.target_keyword,
        p.word_count,
        p.h2_count,
        p.h3_count,
        p.internal_links,
        p.external_authority_links,
        p.promotional_backlinks,
        p.keyword_density_pct,
        p.flesch_reading_ease,
        p.sentiment_subjectivity,
        p.has_author_bio,
        p.meta_description_present,
        f.correct_acceptance_label AS acceptance_status,
        f.correct_tier_label AS engagement_tier
    FROM predictions p
    JOIN feedback f ON f.prediction_id = p.id
    WHERE f.correct_acceptance_label IS NOT NULL
    """
)


def export_retraining_set(output_csv: Path) -> int:
    with engine.connect() as conn:
        df_new = pd.read_sql(QUERY_RETRAINING, conn)

    output_csv.parent.mkdir(parents=True, exist_ok=True)
    df_new.to_csv(output_csv, index=False)
    print(f"Exported {len(df_new)} human-corrected rows to {output_csv}")
    return len(df_new)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Export feedback retraining CSV")
    parser.add_argument("--out", default="retraining_feedback.csv")
    args = parser.parse_args()
    export_retraining_set(Path(args.out))
