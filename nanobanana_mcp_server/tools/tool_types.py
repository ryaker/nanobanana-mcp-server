"""Shared parameter types for the image tools."""

from typing import Literal

AspectRatioType = Literal[
    "1:1",
    "2:3",
    "3:2",
    "3:4",
    "4:3",
    "4:5",
    "5:4",
    "9:16",
    "16:9",
    "21:9",
    "1:4",
    "4:1",
    "1:8",
    "8:1",
]
ResolutionType = Literal["1K", "2K", "4K", "8K"]
BackgroundType = Literal["auto", "opaque", "transparent"]
ThinkingLevelType = Literal["minimal", "medium", "high"]
