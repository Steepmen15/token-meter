# -*- coding: utf-8 -*-
"""Data structures shared by all providers, the aggregator and the UI."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from .money import DEFAULT_USD_RUB
from .settings import Settings


@dataclass
class TokenTotals:
    """Token counters for a set of requests.

    ``total`` is input + output + cache_read + cache_write.
    ``reasoning`` is shown separately: providers usually include it in output,
    so it is not added to ``total`` to avoid double counting.

    Some providers (OpenCode Zen) only report one total number of tokens.
    For them ``total_override`` is set and ``breakdown`` on the provider is False.
    """

    requests: int = 0
    input: int = 0
    output: int = 0
    reasoning: int = 0
    cache_read: int = 0
    cache_write: int = 0
    cost: float = 0.0
    total_override: int | None = None

    @property
    def total(self) -> int:
        if self.total_override is not None:
            return self.total_override
        return self.input + self.output + self.cache_read + self.cache_write

    def add(self, other: "TokenTotals") -> None:
        self.requests += other.requests
        self.input += other.input
        self.output += other.output
        self.reasoning += other.reasoning
        self.cache_read += other.cache_read
        self.cache_write += other.cache_write
        self.cost += other.cost
        if self.total_override is not None or other.total_override is not None:
            self.total_override = self.total + other.total

    def add_message(
        self,
        input_tokens: int,
        output_tokens: int,
        reasoning_tokens: int = 0,
        cache_read: int = 0,
        cache_write: int = 0,
        cost: float = 0.0,
    ) -> None:
        self.requests += 1
        self.input += input_tokens
        self.output += output_tokens
        self.reasoning += reasoning_tokens
        self.cache_read += cache_read
        self.cache_write += cache_write
        self.cost += cost


@dataclass
class ModelUsage:
    model: str
    totals: TokenTotals


@dataclass
class ProviderTokens:
    provider_id: str
    name: str
    source: str
    totals: TokenTotals
    models: list[ModelUsage] = field(default_factory=list)
    breakdown: bool = True
    note: str | None = None


@dataclass
class AccountLine:
    label: str
    value: str
    tone: str = "normal"  # normal | good | warn | dim


@dataclass
class AccountInfo:
    provider_id: str
    name: str
    ok: bool = True
    error: str | None = None
    lines: list[AccountLine] = field(default_factory=list)
    url: str | None = None
    # Short ready-to-show texts for the "All providers" tab: how much is left
    # (balance / remaining limit, already in the user's currency) and how long
    # until the provider resets a limit (only where the provider reports one).
    remaining: str | None = None
    reset: str | None = None


@dataclass
class DashboardData:
    period: str
    generated_at: datetime
    tokens: list[ProviderTokens]
    accounts: list[AccountInfo]
    warnings: list[str] = field(default_factory=list)
    db_path: str | None = None
    # Display preferences chosen in the setup wizard / settings menu.
    settings: Settings = field(default_factory=Settings)
    usd_rub: float = DEFAULT_USD_RUB
    # For the "All providers" tab: ids that have a key / sign-in / config entry,
    # and the full provider catalog known to OpenCode as [(id, name), ...].
    connected: list[str] = field(default_factory=list)
    catalog: list[tuple[str, str]] = field(default_factory=list)
