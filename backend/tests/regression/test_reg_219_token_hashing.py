"""Regression tests for token digest and opaque token helpers."""

from __future__ import annotations

from app.core.security import generate_opaque_token, hash_token_identifier


def test_token_identifier_digest_and_opaque_tokens() -> None:
    digest_a = hash_token_identifier("sample-refresh-token")
    digest_b = hash_token_identifier("sample-refresh-token")
    digest_c = hash_token_identifier("different-token")
    assert digest_a == digest_b
    assert digest_a != digest_c
    assert len(digest_a) == 64

    t1 = generate_opaque_token(24)
    t2 = generate_opaque_token(24)
    assert t1 != t2
    assert len(t1) >= 24
