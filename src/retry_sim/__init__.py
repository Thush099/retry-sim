"""Retry/backoff policy simulator for HTTP clients (requests, httpx, urllib3)."""
from .simulator import simulate_retries, RetryPolicy, SimulationResult
from .analyzer import analyze_policy

__all__ = ["simulate_retries", "RetryPolicy", "SimulationResult", "analyze_policy"]
