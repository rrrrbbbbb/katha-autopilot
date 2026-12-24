"""Cheap first step for scheduled runs. Posts go out at a different, random time every day so the channel never
looks like a robot: one in the morning window (07:00-11:30 IST) and one in the evening window (17:00-21:30 IST).
The random time is fixed per day and window (seeded by the date), and the workflow wakes every hour; this decides
whether the current window's time has come and its post is still missing. Prints skip=true/false for $GITHUB_OUTPUT."""
import hashlib, json, os
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
WINDOWS = [((7, 0), (11, 30)), ((17, 0), (21, 30))]   # IST


def post_time(day, w):
    (h0, m0), (h1, m1) = WINDOWS[w]
    span = (h1 * 60 + m1) - (h0 * 60 + m0)
    r = int(hashlib.sha256(f'{day:%Y-%m-%d}-{w}-katha'.encode()).hexdigest(), 16) % span
    return datetime(day.year, day.month, day.day, h0, m0, tzinfo=IST) + timedelta(minutes=r)


def windows_around(now):
    today = now.astimezone(IST).date()
    out = []
    for d in (today - timedelta(days=1), today):
        for w in range(len(WINDOWS)):
            (h0, m0), _ = WINDOWS[w]
            out.append((datetime(d.year, d.month, d.day, h0, m0, tzinfo=IST), post_time(d, w)))
    return out


if __name__ == '__main__':
    now = datetime.now(timezone.utc)
    start, at = max(((s, t) for s, t in windows_around(now) if t <= now), key=lambda x: x[1])
    try:
        posted = json.load(open('posted.json')).get('posted', [])
    except Exception:
        posted = []
    paused = json.load(open('config.json')).get('paused', False)
    done = paused or any(datetime.fromisoformat(p['date']) >= start for p in posted if p.get('date'))
    end = start + timedelta(minutes=(WINDOWS[0][1][0] - WINDOWS[0][0][0]) * 60 + WINDOWS[0][1][1] - WINDOWS[0][0][1] + 60)
    if now > end:   # too late (e.g. after midnight): skip this window instead of posting at an odd hour
        done = True
    nxt = [t for s, t in windows_around(now + timedelta(days=1)) if t > now]
    print(f'window from {start.astimezone(IST):%d %b %H:%M} IST, post time {at.astimezone(IST):%H:%M} IST, '
          f'paused: {paused}, skip: {done}; next post time {min(nxt).astimezone(IST):%d %b %H:%M} IST')
    with open(os.environ.get('GITHUB_OUTPUT', '/dev/null'), 'a') as f:
        f.write(f"skip={'true' if done else 'false'}\n")
