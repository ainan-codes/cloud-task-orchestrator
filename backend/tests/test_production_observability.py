import os
import sys
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "postgresql://test:test@127.0.0.1:1/test")

import poster
import queue_health


def test_rejected_meta_response_does_not_create_zero_metrics():
    response = Mock(status_code=403, ok=False)
    response.json.return_value = {"error": {"code": 200, "message": "private detail"}}

    with patch("poster.requests.get", return_value=response):
        result = poster.fetch_reel_insights("video", "token")

    assert result == {"error": "Meta Insights rejected the request (HTTP 403, code 200)"}


def test_confirmed_zero_is_distinct_from_missing_meta_data():
    response = Mock(status_code=200, ok=True)
    response.json.return_value = {
        "data": [{"name": "fb_reels_total_plays", "values": [{"value": 0}]}]
    }
    with patch("poster.requests.get", return_value=response):
        assert poster.fetch_reel_insights("video", "token") == {"views": 0}
        response.json.return_value = {"data": []}
        assert "error" in poster.fetch_reel_insights("video", "token")


def test_source_check_distinguishes_missing_file_from_provider_failure():
    response = Mock(status_code=404)
    with patch("queue_health.drive._get_thread_session") as session:
        session.return_value.get.return_value = response
        assert queue_health.inspect_source("drive-id", "token") == "missing_or_inaccessible"
        response.status_code = 429
        assert queue_health.inspect_source("drive-id", "token") == "check_unavailable"
        response.status_code = 200
        response.json.return_value = {"id": "drive-id", "trashed": True}
        assert queue_health.inspect_source("drive-id", "token") == "trashed"


def test_source_check_does_not_fetch_external_media():
    with patch("queue_health.drive._get_thread_session") as session:
        assert queue_health.inspect_source("https://example.com/video.mp4", "token") == "other_source_unchecked"
        assert queue_health.inspect_source(None, None) == "missing_reference"
        session.assert_not_called()


def test_analytics_view_includes_unmeasured_posts_and_hides_legacy_zeroes():
    import app

    ledger = [
        {"fb_creation_id": key, "posted_at": None}
        for key in ("no-snapshot", "legacy-zeroes", "confirmed-zero")
    ]
    all_zeroes = dict.fromkeys(("views", "likes", "comments", "shares", "reach"), 0)
    snapshots = [
        {"fb_creation_id": "legacy-zeroes", "captured_at": None, **all_zeroes},
        {"fb_creation_id": "confirmed-zero", "captured_at": None, "views": 0},
    ]
    with patch.object(app.db, "posted_ledger_for_page", return_value=ledger):
        with patch.object(app.db, "analytics_for_page", return_value=snapshots):
            result = app.page_analytics(1)

    assert [row["views"] for row in result] == [0, None, None]
