from business.revocations import RevokedUsers


def test_unknown_user_is_not_revoked():
    assert not RevokedUsers(ttl_seconds=60).is_revoked("u1")


def test_added_user_is_revoked():
    revoked = RevokedUsers(ttl_seconds=60)
    revoked.add("u1")
    assert revoked.is_revoked("u1")


def test_revocation_expires_after_the_ttl():
    now = [0.0]
    revoked = RevokedUsers(ttl_seconds=60, clock=lambda: now[0])
    revoked.add("u1")

    now[0] = 59.0
    assert revoked.is_revoked("u1")
    now[0] = 60.0
    assert not revoked.is_revoked("u1")


def test_adding_again_extends_the_revocation():
    now = [0.0]
    revoked = RevokedUsers(ttl_seconds=60, clock=lambda: now[0])
    revoked.add("u1")
    now[0] = 50.0
    revoked.add("u1")

    now[0] = 100.0
    assert revoked.is_revoked("u1")


def test_adding_drops_the_expired_entries():
    now = [0.0]
    revoked = RevokedUsers(ttl_seconds=60, clock=lambda: now[0])
    revoked.add("old")
    now[0] = 120.0
    revoked.add("new")

    assert not revoked.is_revoked("old")
    assert revoked.is_revoked("new")