"""Run configuration files (``configs/*.yaml``)."""

from pathlib import Path
from typing import Annotated, Literal, Self

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from bias_bench.tasks import InvalidFileError, read_yaml, validation_problems, yaml_problem


class ConfigFileError(InvalidFileError):
    what = "run config"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ModelConfig(_Strict):
    adapter: Literal["ollama", "openai"] = "ollama"
    tag: str = Field(min_length=1)
    base_url: str | None = None  # default for ollama: http://localhost:11434; required for openai
    api_key_env: str | None = None  # name of an environment variable holding the key (openai only)
    think: bool | None = None  # None = not sent, for models without a thinking mode

    @model_validator(mode="after")
    def _check(self) -> Self:
        if self.adapter == "openai" and not self.base_url:
            raise ValueError(f"model {self.tag!r}: the openai adapter needs a base_url")
        if self.adapter == "ollama" and self.api_key_env:
            raise ValueError(f"model {self.tag!r}: api_key_env is only for the openai adapter")
        return self


class RunConfig(_Strict):
    run_id: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
    # Plain task ids only (a file name in tasks/, without .yaml), so a config can't point into tasks/drafts/.
    tasks: list[Annotated[str, Field(pattern=r"^[a-z0-9_]+$")]] = Field(min_length=1)
    n: int = Field(ge=1)  # trials per model x variant x condition
    seed: int
    temperature: float = Field(ge=0)
    top_k: int | None = Field(default=None, ge=0)
    top_p: float | None = Field(default=None, gt=0, le=1)
    max_tokens: int | None = Field(default=1024, ge=1)  # decided after pilot-v3, where 256 cut off long replies
    models: list[ModelConfig] = Field(min_length=1)

    @model_validator(mode="after")
    def _check(self) -> Self:
        tags = [m.tag for m in self.models]
        if len(set(tags)) != len(tags):
            raise ValueError(f"models {tags} contain a duplicate")
        if len(set(self.tasks)) != len(self.tasks):
            raise ValueError(f"tasks {self.tasks} contain a duplicate")
        return self


def load_config(path: Path) -> RunConfig:
    path = Path(path)
    try:
        data = read_yaml(path)
    except yaml.YAMLError as error:
        raise ConfigFileError(path, [yaml_problem(error)]) from error
    except OSError as error:
        raise ConfigFileError(path, [f"cannot read the file: {error.strerror}"]) from error
    if not isinstance(data, dict):
        raise ConfigFileError(path, ["the file must be a mapping of fields (run_id, tasks, models, ...)"])
    try:
        return RunConfig.model_validate(data)
    except ValidationError as error:
        raise ConfigFileError(path, validation_problems(error, data)) from error
