"""Loads the Markdown prompts in this folder."""

from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field

from app.llm.pricing import ModelTier

PROMPTS_DIR = Path(__file__).parent


class Prompt(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    version: str
    model_tier: ModelTier
    text: str = Field(min_length=1)


def load_prompt(prompt_id: str, folder: Path = PROMPTS_DIR) -> Prompt:
    content = (folder / f"{prompt_id}.md").read_text(encoding="utf-8")
    parts = content.split("---\n", 2)
    if len(parts) != 3 or parts[0]:
        raise ValueError(f"prompt {prompt_id}: no front matter")
    prompt = Prompt(**yaml.safe_load(parts[1]), text=parts[2].strip())
    if prompt.id != prompt_id:
        raise ValueError(f"prompt {prompt_id}: front matter says {prompt.id}")
    return prompt
