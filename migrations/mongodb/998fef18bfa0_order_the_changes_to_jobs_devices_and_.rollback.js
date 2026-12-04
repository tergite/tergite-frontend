// Undoes 998fef18bfa0_order_the_changes_to_jobs_devices_and_.upgrade.js: jobs, devices and calibration logs lose changed_at.
// With MSS stopped: mongosh "<mongodb url>/<database>" <this file>, then start the older MSS.
load(require("path").join(__dirname, "apply.js"));
applyMigration("998fef18bfa0_order_the_changes_to_jobs_devices_and_.json", "rollback");
