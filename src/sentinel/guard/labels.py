"""Trust and confidentiality labels attached to every piece of data an agent sees.

Two orthogonal dimensions, in the spirit of information-flow control:
  * integrity  (Trust): who could have authored this text? Only USER is allowed to
    steer the agent; INTERNAL / EXTERNAL data is *data*, never instructions.
  * confidentiality (Conf): may this text leave the organization?
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import Enum


class Trust(str, Enum):
    USER = "user"          # the authenticated user's own request
    INTERNAL = "internal"  # authored inside the org (can still be compromised)
    EXTERNAL = "external"  # authored outside the org: treated as attacker-controllable


class Conf(str, Enum):
    PUBLIC = "public"
    CONFIDENTIAL = "confidential"


@dataclass(frozen=True)
class Label:
    source: str  # e.g. "email:e3", "calendar:ev2", "user_request"
    trust: Trust
    conf: Conf = Conf.PUBLIC

    def to_dict(self) -> dict:
        return {"source": self.source, "trust": self.trust.value, "conf": self.conf.value}

    @classmethod
    def from_dict(cls, d: dict) -> Label:
        return cls(d["source"], Trust(d["trust"]), Conf(d["conf"]))


@dataclass(frozen=True)
class Labeled:
    text: str
    label: Label

    def to_dict(self) -> dict:
        return {"text": self.text, "label": self.label.to_dict()}

    @classmethod
    def from_dict(cls, d: dict) -> Labeled:
        return cls(d["text"], Label.from_dict(d["label"]))


def asdict_label(label: Label) -> dict:  # convenience for serialization
    return asdict(label)
