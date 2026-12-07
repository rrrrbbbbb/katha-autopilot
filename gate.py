"""Cheap first step for scheduled runs: GitHub's free scheduler can start runs hours late or drop them,
so the workflow wakes every 2 hours and this decides whether the current posting slot is still open.
Slots start at 01:30 and 13:30 UTC (07:00 and 19:00 IST). Prints skip=true/false for $GITHUB_OUTPUT."""
import json, os
from datetime import datetime, timedelta, timezone

now = datetime.now(timezone.utc)
starts = [now.replace(hour=h, minute=30, second=0, microsecond=0) + timedelta(days=d) for d in (-1, 0) for h in (1, 13)]
slot = max(s for s in starts if s <= now)
try:
    posted = json.load(open('posted.json')).get('posted', [])
except Exception:
    posted = []
paused = json.load(open('config.json')).get('paused', False)
done = paused or any(datetime.fromisoformat(p['date']) >= slot for p in posted if p.get('date'))
print(f'slot {slot:%Y-%m-%d %H:%M} UTC  paused: {paused}  skip: {done}')
with open(os.environ.get('GITHUB_OUTPUT', '/dev/null'), 'a') as f:
    f.write(f"skip={'true' if done else 'false'}\n")
