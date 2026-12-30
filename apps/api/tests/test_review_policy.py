from app.review_policy import may_review_incident, may_review_privacy_request


def test_incident_submitter_cannot_review_own_incident():
    assert not may_review_incident(123, 123)
    assert may_review_incident(123, 456)


def test_privacy_requester_cannot_review_own_request():
    assert not may_review_privacy_request(123, 123)
    assert may_review_privacy_request(123, 456)


def test_only_reported_account_can_submit_appeal():
    from app.review_policy import may_submit_appeal

    assert may_submit_appeal(123, 123)
    assert not may_submit_appeal(123, 456)


def test_community_admin_can_only_toggle_alerts():
    from app.review_policy import may_update_community_settings

    assert may_update_community_settings("user", False, True, {"alerts_enabled"})
    assert not may_update_community_settings("user", False, True, {"observations_enabled"})
    assert not may_update_community_settings("user", False, True, {"alert_categories"})
    assert not may_update_community_settings("user", False, True, {"network_enabled"})


def test_community_owner_can_manage_local_settings_but_not_network_approval():
    from app.review_policy import may_update_community_settings

    assert may_update_community_settings("user", True, False, {"observations_enabled", "alert_categories"})
    assert not may_update_community_settings("user", True, False, {"network_enabled"})


def test_only_superadmin_can_change_network_participation_setting():
    from app.review_policy import may_update_community_settings

    assert may_update_community_settings("super_admin", False, False, {"network_enabled"})
    assert not may_update_community_settings("network_admin", False, False, {"network_enabled"})
    assert not may_update_community_settings("network_moderator", False, False, {"alerts_enabled"})


def test_empty_community_settings_patch_is_not_authorized():
    from app.review_policy import may_update_community_settings

    assert not may_update_community_settings("user", True, False, set())


def test_incident_material_is_limited_to_assignee_with_senior_override():
    from app.review_policy import may_access_assigned_incident

    assert may_access_assigned_incident("network_moderator", 10, 10)
    assert not may_access_assigned_incident("network_moderator", 11, 10)
    assert may_access_assigned_incident("network_moderator", 11, None)
    assert may_access_assigned_incident("network_admin", 11, 10)
    assert may_access_assigned_incident("senior_moderator", 11, 10)
    assert may_access_assigned_incident("super_admin", 11, 10)
    assert not may_access_assigned_incident("user", 10, 10)
    assert not may_access_assigned_incident("user", 10, None)


def test_only_superadmin_can_approve_or_change_network_participation():
    from app.review_policy import may_update_network_community_settings

    assert may_update_network_community_settings("super_admin", False, {"network_enabled"})
    assert not may_update_network_community_settings("network_admin", False, {"network_enabled"})
    assert not may_update_network_community_settings("network_admin", False, {"alerts_enabled"})
    assert not may_update_network_community_settings("network_admin", True, {"network_enabled"})
    assert may_update_network_community_settings("network_admin", True, {"alerts_enabled", "alert_categories"})
    assert not may_update_network_community_settings("network_moderator", True, {"alerts_enabled"})
    assert not may_update_network_community_settings("user", True, {"alerts_enabled"})
    assert not may_update_network_community_settings("super_admin", True, set())
