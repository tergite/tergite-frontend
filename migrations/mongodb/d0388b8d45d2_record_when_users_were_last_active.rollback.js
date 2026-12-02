// Undoes d0388b8d45d2_record_when_users_were_last_active.upgrade.js: users lose last_active_at.
// With MSS stopped: mongosh "<mongodb url>/<database>" <this file>, then start the older MSS.
load(require("path").join(__dirname, "apply.js"));
applyMigration("d0388b8d45d2_record_when_users_were_last_active.json", "rollback");
