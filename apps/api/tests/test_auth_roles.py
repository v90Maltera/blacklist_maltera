from app.auth import resolve_actor_role


def test_configured_superadmin_has_highest_precedence():
    assert resolve_actor_role(
        100, {100}, {100}, {100}, "network_admin"
    ) == "super_admin"


def test_configured_senior_moderator_precedes_network_moderator():
    assert resolve_actor_role(
        100, set(), {100}, {100}, "network_admin"
    ) == "senior_moderator"


def test_configured_network_moderator_precedes_database_assignment():
    assert resolve_actor_role(
        100, set(), set(), {100}, "network_admin"
    ) == "network_moderator"


def test_database_assignment_grants_only_supported_network_roles():
    for role in ("network_admin", "network_moderator", "senior_moderator"):
        assert resolve_actor_role(100, set(), set(), set(), role) == role


def test_community_membership_or_unknown_role_never_grants_network_access():
    for role in (None, "community_admin", "owner", "super_admin", "user", "unknown"):
        assert resolve_actor_role(100, set(), set(), set(), role) == "user"


def test_unassigned_account_is_an_ordinary_user():
    assert resolve_actor_role(100, set(), set(), set(), None) == "user"
