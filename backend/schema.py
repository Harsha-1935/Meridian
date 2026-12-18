from typing import Literal, Annotated
from pydantic import BaseModel, Field, ConfigDict, model_validator, StringConstraints
from modules.engine import weights
from modules.parser import catalog, aliases

Word = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=75, pattern=r"^[^,\r\n]+$"
    ),
]


class Base(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        str_max_length=20000,
        allow_inf_nan=False,
    )


class Settings(Base):
    Weights: dict[str, Annotated[int, Field(ge=0, le=100)]] = weights
    Bands: tuple[int, int] = (45, 75)
    SemanticShare: int = Field(0, ge=0, le=100)
    Catalog: dict[Word, Word] = Field(default=catalog, min_length=1, max_length=300)
    Aliases: dict[Word, Word] = Field(default=aliases, max_length=300)
    Retention: Literal[0, 1, 7, 30, 90] = 0
    Keep: bool = False
    Theme: Literal["Light", "Dark"] = "Light"
    Compact: bool = False

    @model_validator(mode="after")
    def rules(self):
        names = [*self.Catalog, *self.Aliases]
        if (
            len(set(n.casefold() for n in names)) != len(names)
            or not set(self.Aliases.values()) <= self.Catalog.keys()
        ):
            raise ValueError("Duplicate or invalid alias")
        if (
            self.Weights.keys() != weights.keys()
            or sum(self.Weights.values()) != 100
            or not 0 <= self.Bands[0] < self.Bands[1] <= 100
        ):
            raise ValueError("Invalid weights or thresholds")
        return self


class Description(Base):
    Description: str = Field(min_length=1)


class Job(Description):
    Title: str = Field(min_length=1, max_length=140)
    Company: str = Field("", max_length=140)
    Required: list[Word] = Field(default=[], max_length=300)
    Preferred: list[Word] = Field(default=[], max_length=300)
    Years: float = Field(0, ge=0, le=80)
    Degree: str = Field("", max_length=400)
    Extra: str = Field("", max_length=3000)

    @model_validator(mode="after")
    def distinct(self):
        if set(self.Required) & set(self.Preferred):
            raise ValueError("Overlapping requirements")
        return self


class Approval(Base):
    model_config = ConfigDict(str_max_length=100000)
    corrections: dict[str, dict[str, str | bool]] = Field(default={}, max_length=20)
