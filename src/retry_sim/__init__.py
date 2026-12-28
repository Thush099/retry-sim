"""Retry/backoff policy simulator for HTTP clients (requests, httpx, urllib3)."""

from .analyzer import analyze_policy
from .simulator import RetryPolicy, SimulationResult, simulate_retries

__all__ = ["simulate_retries", "RetryPolicy", "SimulationResult", "analyze_policy"]
