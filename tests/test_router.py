"""Router simulations: failover on 429/5xx/timeouts, breakers, budgets, no loops."""

from __future__ import annotations

import pytest

from literature_mcp.router.breaker import BASE_COOLDOWN_S
from literature_mcp.router.capabilities import Capability, Discipline
from literature_mcp.router.errors import AllProvidersFailedError, FailureKind, ProviderError
from literature_mcp.router.router import MAX_CALLS_PER_TOOL_CALL, CapabilityRouter, RoutedCall
from tests.fakes import ScriptedProvider, make_work

SEARCH = RoutedCall(Capability.SEARCH_TEXT, request=None)


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def rate_limited() -> ProviderError:
    return ProviderError(FailureKind.RATE_LIMITED, "HTTP 429", retry_after_s=60)


async def test_429_on_first_provider_fails_over_to_second():
    alpha = ScriptedProvider("alpha", [rate_limited()], priority=1)
    beta = ScriptedProvider("beta", [[make_work("T", "10.1/x", "beta")]], priority=2)
    result = await CapabilityRouter([alpha, beta]).first_success(SEARCH)
    assert [name for name, _ in result.answers] == ["beta"]
    assert result.failed_providers == ["alpha"]
    assert result.attempts[0].outcome == "rate_limited"


async def test_all_providers_down_raises_clear_error_without_looping():
    providers = [ScriptedProvider(f"p{i}", [ProviderError(FailureKind.UNAVAILABLE, "HTTP 503")])
                 for i in range(3)]
    with pytest.raises(AllProvidersFailedError) as error:
        await CapabilityRouter(providers).first_success(SEARCH)
    message = str(error.value)
    assert "p0: unavailable" in message and "p2: unavailable" in message
    assert all(p.calls == 1 for p in providers)


async def test_calls_are_capped_per_tool_call():
    providers = [ScriptedProvider(f"p{i}", [ProviderError(FailureKind.TIMEOUT, "slow")])
                 for i in range(MAX_CALLS_PER_TOOL_CALL + 2)]
    with pytest.raises(AllProvidersFailedError):
        await CapabilityRouter(providers).first_success(SEARCH)
    assert sum(p.calls for p in providers) == MAX_CALLS_PER_TOOL_CALL


async def test_open_breaker_skips_provider_until_cooldown_ends():
    clock = FakeClock()
    alpha = ScriptedProvider("alpha", [ProviderError(FailureKind.UNAVAILABLE, "503"),
                                       [make_work("A", None, "alpha")]], priority=1)
    beta = ScriptedProvider("beta", [[make_work("B", None, "beta")],
                                     ProviderError(FailureKind.UNAVAILABLE, "502")], priority=2)
    router = CapabilityRouter([alpha, beta], clock=clock)
    await router.first_success(SEARCH)
    with pytest.raises(AllProvidersFailedError) as error:
        await router.first_success(SEARCH)  # beta now fails, alpha is still cooling down
    assert "alpha: skipped_breaker_open" in str(error.value)
    assert alpha.calls == 1
    clock.now += 2 * BASE_COOLDOWN_S + 1
    third = await router.first_success(SEARCH)
    assert [name for name, _ in third.answers] == ["alpha"]
    assert router.breakers["alpha"].state == "closed"


async def test_retry_after_longer_than_backoff_is_respected():
    clock = FakeClock()
    alpha = ScriptedProvider("alpha", [rate_limited()])
    router = CapabilityRouter([alpha, ScriptedProvider("beta", [[1]])], clock=clock)
    await router.first_success(SEARCH)
    assert router.breakers["alpha"].seconds_until_retry() == pytest.approx(60)


async def test_budget_below_margin_moves_to_next_provider():
    alpha = ScriptedProvider("alpha", [[1]], priority=1, requests_per_day=100)
    alpha.budget.record_report(remaining=2, limit=100)
    beta = ScriptedProvider("beta", [[make_work("B", None, "beta")]], priority=2)
    result = await CapabilityRouter([alpha, beta]).first_success(SEARCH)
    assert result.attempts[0].outcome == "skipped_budget"
    assert alpha.calls == 0 and beta.calls == 1


async def test_missing_key_is_reported_not_called(monkeypatch):
    monkeypatch.delenv("FAKE_KEY", raising=False)
    keyed = ScriptedProvider("keyed", [[1]], priority=1, auth="key", key_env="FAKE_KEY")
    free = ScriptedProvider("free", [[make_work("F", None, "free")]], priority=2)
    result = await CapabilityRouter([keyed, free]).first_success(SEARCH)
    assert result.attempts[0].outcome == "auth_missing"
    assert "FAKE_KEY" in (result.attempts[0].detail or "")
    assert keyed.calls == 0


async def test_empty_answer_tries_next_but_is_not_an_error():
    alpha = ScriptedProvider("alpha", [None], priority=1)
    beta = ScriptedProvider("beta", [None], priority=2)
    result = await CapabilityRouter([alpha, beta]).first_success(
        RoutedCall(Capability.GET_WORK, request=None))
    assert result.answers == [] and [a.outcome for a in result.attempts] == ["empty", "empty"]


async def test_adapter_crash_is_contained_and_fails_over():
    alpha = ScriptedProvider("alpha", [KeyError("results")], priority=1)
    beta = ScriptedProvider("beta", [[1]], priority=2)
    result = await CapabilityRouter([alpha, beta]).first_success(SEARCH)
    assert result.attempts[0].outcome == "bad_response"
    assert [name for name, _ in result.answers] == ["beta"]


async def test_discipline_routing_puts_specialist_first():
    general = ScriptedProvider("general", [[1]], priority=1)
    biomed = ScriptedProvider("biomed", [[2]], priority=50,
                              disciplines=[Discipline.BIOMEDICAL])
    router = CapabilityRouter([general, biomed])
    order = [p.name for p in router.candidates(Capability.SEARCH_TEXT, Discipline.BIOMEDICAL)]
    assert order == ["biomed", "general"]
    order = [p.name for p in router.candidates(Capability.SEARCH_TEXT, Discipline.GENERAL)]
    assert order == ["general", "biomed"]


async def test_fan_out_collects_survivors_and_reports_failures():
    alpha = ScriptedProvider("alpha", [rate_limited()])
    beta = ScriptedProvider("beta", [[1]])
    gamma = ScriptedProvider("gamma", [[2]])
    result = await CapabilityRouter([alpha, beta, gamma]).fan_out(SEARCH)
    assert sorted(name for name, _ in result.answers) == ["beta", "gamma"]
    assert result.failed_providers == ["alpha"]


async def test_disabled_provider_is_never_called():
    off = ScriptedProvider("off", [[1]], enabled=False)
    on = ScriptedProvider("on", [[2]])
    await CapabilityRouter([off, on]).first_success(SEARCH)
    assert off.calls == 0
