// Brings MongoDB to Alembic revision 998fef18bfa0: jobs, devices and calibration logs gain changed_at.
// MSS applies it on start; by hand, with MSS stopped: mongosh "<mongodb url>/<database>" <this file>
load(require("path").join(__dirname, "apply.js"));
applyMigration("998fef18bfa0_order_the_changes_to_jobs_devices_and_.json", "upgrade");
