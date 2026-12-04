# This code is part of Tergite
#
# (C) Copyright Chalmers Next Labs AB 2026
#
# This code is licensed under the Apache License, Version 2.0. You may
# obtain a copy of this license in the LICENSE.txt file in the root directory
# of this source tree or at http://www.apache.org/licenses/LICENSE-2.0.
#
# Any modifications or derivative works of this code must retain this
# copyright notice, and modified files need to carry a notice indicating
# that they have been altered from the originals.

"""Integration tests for the privacy summary at /privacy"""

import settings


def test_anyone_can_read_how_their_data_is_handled(client, monkeypatch):
    monkeypatch.setattr(settings.CONFIG.privacy, "contact_email", "dpo@example.com")

    with client as client:
        response = client.get("/privacy")

    got = response.json()
    assert response.status_code == 200
    assert got["contact_email"] == "dpo@example.com"
    assert got["notice_days"] == settings.CONFIG.notices.retention_days
    assert got["is_exported"] is (settings.CONFIG.export is not None)
    assert got["inactive_user_days"] == settings.CONFIG.retention.inactive_user_days
