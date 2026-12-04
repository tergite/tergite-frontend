// Brings MongoDB to Alembic revision d0388b8d45d2: existing users count as active now.
// MSS applies it on start; by hand, with MSS stopped: mongosh "<mongodb url>/<database>" <this file>
load(require("path").join(__dirname, "apply.js"));
applyMigration("d0388b8d45d2_record_when_users_were_last_active.json", "upgrade");
