from earthdetail.updater import _version_key


def test_version_key_accepts_semver_triplet():
    assert _version_key("v0.1.2") == (0, 1, 2)
    assert _version_key("1.12.0") == (1, 12, 0)


def test_version_key_rejects_unexpected_versions():
    assert _version_key("latest") is None
    assert _version_key("1.2") is None
    assert _version_key("1.2.3-beta") is None
