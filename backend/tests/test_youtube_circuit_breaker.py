import os
import sys
import unittest
from contextlib import contextmanager
from unittest.mock import MagicMock, patch

backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

import youtube_runner


class TestYouTubeCircuitBreaker(unittest.TestCase):
    def test_error_classification(self):
        self.assertTrue(
            youtube_runner.is_youtube_auth_or_suspension_error(
                '<HttpError 403 "The YouTube account of the authenticated user is suspended." reason=authenticatedUserAccountSuspended>'
            )
        )
        self.assertTrue(
            youtube_runner.is_youtube_auth_or_suspension_error(
                "('invalid_grant: Token has been expired or revoked.')"
            )
        )
        self.assertTrue(
            youtube_runner.is_youtube_auth_or_suspension_error("unauthorized_client: Unauthorized")
        )
        self.assertFalse(
            youtube_runner.is_youtube_auth_or_suspension_error(
                '<HttpError 500 when requesting None returned "Internal error encountered.">'
            )
        )
        self.assertFalse(youtube_runner.is_youtube_auth_or_suspension_error("Connection timed out"))

    def test_run_due_youtube_jobs_trips_breaker_and_skips_channel(self):
        due_jobs = [
            {"id": 101, "channel_id": 7, "channel_title": "TestChannel", "title": "Short 1"},
            {"id": 102, "channel_id": 7, "channel_title": "TestChannel", "title": "Short 2"},
        ]

        executed_queries = []

        class FakeCursor:
            def __init__(self):
                self._next_fetchall = []
                self._next_fetchone = {"id": 101}

            def execute(self, sql, params=None):
                executed_queries.append((sql, params))
                if "FROM youtube_jobs j" in sql:
                    self._next_fetchall = due_jobs
                elif "UPDATE youtube_jobs SET status = 'posting'" in sql:
                    self._next_fetchone = {"id": params[0]} if params else {"id": 101}

            def fetchall(self):
                return self._next_fetchall

            def fetchone(self):
                return self._next_fetchone

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        class FakeConn:
            def cursor(self):
                return FakeCursor()

            def commit(self):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        @contextmanager
        def fake_conn():
            yield FakeConn()

        with (
            patch.object(youtube_runner.db, "_conn", side_effect=fake_conn),
            patch.object(youtube_runner, "get_daily_uploaded_count", return_value=0),
            patch.object(
                youtube_runner,
                "execute_youtube_job",
                side_effect=RuntimeError("authenticatedUserAccountSuspended"),
            ) as mock_exec,
            patch.object(youtube_runner, "_trip_channel_circuit_breaker") as mock_breaker,
        ):
            posted, failed = youtube_runner.run_due_youtube_jobs(limit=5)

        self.assertEqual(posted, 0)
        self.assertEqual(failed, 1)
        # Second queued job for the same channel must be skipped in the same cycle
        self.assertEqual(mock_exec.call_count, 1)
        mock_breaker.assert_called_once_with(7, "authenticatedUserAccountSuspended")
        self.assertTrue(any("AND c.is_connected = true" in q for q, _ in executed_queries))


if __name__ == "__main__":
    unittest.main()
