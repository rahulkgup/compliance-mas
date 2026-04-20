"""Login to Hugging Face using HF_TOKEN environment variable."""

import os

from huggingface_hub import login

token = os.environ.get("HF_TOKEN")
if not token:
    raise ValueError("HF_TOKEN environment variable not set")

login(token=token)
print("Login successful")
