from app.review_policy import may_review_incident, may_review_privacy_request


def test_incident_submitter_cannot_review_own_incident():
    assert not may_review_incident(123, 123)
    assert may_review_incident(123, 456)


def test_privacy_requester_cannot_review_own_request():
    assert not may_review_privacy_request(123, 123)
    assert may_review_privacy_request(123, 456)
