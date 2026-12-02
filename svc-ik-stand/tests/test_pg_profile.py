"""The `pg` profile: skipped on sqlite, run with STAPEL_TEST_DB set."""
import pytest


@pytest.mark.pg
@pytest.mark.django_db
def test_pg_profile_reaches_postgresql():
    from django.db import connection

    assert connection.vendor == "postgresql"
