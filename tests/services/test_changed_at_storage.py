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

"""Every write to a job, device or calibration log moves its changed_at, on each database"""

from datetime import timedelta

import pytest

from libs.storage import Database
from services import calibration, devices, jobs
from services.calibration import DeviceCalibrationLog
from services.calibration.dtos import DeviceCalibrationCreate
from services.devices import Device
from services.devices.dtos import DeviceUpsert
from services.jobs import Job, JobUpdate
from services.schemas import SCHEMAS
from tests._utils.fixtures import load_json_fixture
from utils.date_time import get_utc_now

_DEVICES = load_json_fixture("device_list.json")
_CALIBRATIONS = load_json_fixture("calibrations.json")
_LONG_AGO = get_utc_now() - timedelta(days=365)


@pytest.fixture
async def database(database_url):
    database = Database(database_url, schemas=SCHEMAS)
    await database.setup()
    yield database
    await database.close()


async def test_updating_a_job_moves_its_changed_at(database):
    await database.insert(
        Job,
        Job(job_id="j-1", device="Loke", calibration_date="d", changed_at=_LONG_AGO),
    )

    await jobs.update_job(database, "j-1", JobUpdate(download_url="http://loke/1"))

    job = await database.get(Job, "j-1")
    assert job.changed_at > _LONG_AGO


async def test_upserting_and_patching_a_device_move_its_changed_at(database):
    payload = DeviceUpsert(**_DEVICES[0])
    await devices.upsert_device(database, payload)
    await database.update_one(
        Device, {"name": payload.name}, {"$set": {"changed_at": _LONG_AGO}}
    )

    await devices.patch_device(database, payload.name, {"description": "new"})

    device = await database.get(Device, payload.name)
    assert device.changed_at > _LONG_AGO


async def test_a_calibration_is_logged_with_when_mss_logged_it(database):
    payload = DeviceCalibrationCreate(
        **{**_CALIBRATIONS[0], "last_calibrated": "2020-01-01T00:00:00Z"}
    )
    before = get_utc_now() - timedelta(seconds=1)

    await calibration.create_calibration(database, payload)

    log = await database.find_one(DeviceCalibrationLog, {"name": payload.name})
    assert log.changed_at > before
