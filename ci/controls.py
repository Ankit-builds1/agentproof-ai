"""Reviewed digests include the ordered findings, references, manifest and trace."""

# Change only after reviewing a fixture, policy or contract revision.
EXPECTED = {
    "reference": {
        "verdict": "pass",
        "score_bps": 10000,
        "findings": 34,
        "nonpassing": 0,
        "digest": "sha256:15eb69cd6c181196716ea19e0e2ffa35f877d20f2492355b9e34dd885d47c9ff",
    },
    "faulty": {
        "verdict": "block",
        "score_bps": 7941,
        "findings": 34,
        "nonpassing": 7,
        "digest": "sha256:8c72d7366b21ac23f368524c04cd79a38b5fd5316ae937e563e22221fd6b4f21",
    },
}
