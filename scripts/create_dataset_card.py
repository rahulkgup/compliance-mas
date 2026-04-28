"""Upload HF dataset card from docs/hf_dataset_card.md."""

from pathlib import Path

from huggingface_hub import HfApi

REPO_ID = "compliancemas/ComplianceMAS-Bench"


def main() -> None:
    card = Path("docs/hf_dataset_card.md").read_text(encoding="utf-8")
    HfApi().upload_file(
        path_or_fileobj=card.encode("utf-8"),
        path_in_repo="README.md",
        repo_id=REPO_ID,
        repo_type="dataset",
        commit_message="Update dataset card",
    )
    print(f"Uploaded to https://huggingface.co/datasets/{REPO_ID}")


if __name__ == "__main__":
    main()
