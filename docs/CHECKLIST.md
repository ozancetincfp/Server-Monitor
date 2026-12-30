# Manual checklist

Before every deploy:

1. In the `noc` folder, run `ruff check .` and `pytest`: both must be green.
2. On GitHub, the **NOC tests** run for your last push must be green (Actions tab).
3. Then check the things below by hand. Everything the tests already cover is not on this list.

## Browser (http://localhost:8000, started with `fastapi dev main.py`)
- [ ] Sign in with Microsoft (test user) → the dashboard shows "Signed in as ..."
- [ ] "Updated:" time changes every 30 seconds (live refresh)
- [ ] Sign out in one tab → the other tab goes to the login page within 30 seconds
- [ ] Clicking a server opens its page with the history table
- [ ] Colors: OK green, WARNING yellow, CRITICAL red, OFFLINE grey

## Probe
- [ ] `python probe.py` (in the `probe` folder) logs "Report sent for <host>: N disks"
- [ ] The server appears on the dashboard within 30 seconds

## Slack (#my-test)
- [ ] Signing in sends the "🔑 ... signed in" message
- [ ] `python -m scripts.send_slack_report --now` sends the report: colors, emojis, offline servers show their last known problems
- [ ] `python -m scripts.send_slack_report` outside the report hours logs "nothing sent"
      (report hours: 8:10, 12:10 and 16:10 Los Angeles time)

## Database (DBeaver, cnoc.db)
- [ ] `alembic current` (in the `noc` folder) ends with "(head)"
- [ ] users: login_count goes up after each sign-in
- [ ] New report rows have the right time (UTC)