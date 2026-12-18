# Manual checklist

Run `pytest` first (all green), then check these by hand before every deploy.

## Browser (http://localhost:8000)
- [ ] Sign in with Microsoft (test user) → dashboard shows "Signed in as ..."
- [ ] "Updated:" time changes every 30 seconds (live refresh)
- [ ] Sign out in one tab → the other tab goes to the login page within 30 seconds
- [ ] Server page shows the history table
- [ ] Colors: OK green, WARNING yellow, CRITICAL red, OFFLINE grey

## OFFLINE
- [ ] A server that hasn't reported for more than OFFLINE_HOURS shows OFFLINE

## Slack
- [ ] Signing in sends the "🔑 ... signed in" message
- [ ] The Slack report looks right: colors, emojis, offline servers show their last known problems

## Database (DBeaver)
- [ ] users: login_count goes up after each sign-in
- [ ] New report rows have the right time (UTC)

## Probe
- [ ] The probe log says "Report sent for <host>: N disks"
