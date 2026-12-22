"""Check the Cloudflare Workers AI free allowance: one tiny test picture, plus (if the token may read it) neurons used per hour."""
import datetime, json, requests
import images

acc, tok = images._cf_account(), images._cf_clean()[1]
H = {'Authorization': f'Bearer {tok}'}

try:
    images._cloudflare('a small red flower', 1, 256, 256)
    print('TEST PICTURE: ok - the free allowance is available now')
except Exception as e:
    print('TEST PICTURE: failed -', str(e)[:200])

now = datetime.datetime.now(datetime.timezone.utc)
q = """query($a:String!,$s:Time!,$e:Time!){viewer{accounts(filter:{accountTag:$a}){
 aiInferenceAdaptiveGroups(limit:200,filter:{datetime_geq:$s,datetime_leq:$e},orderBy:[datetimeHour_ASC]){
  sum{totalNeurons} dimensions{datetimeHour modelId}}}}}"""
v = {'a': acc, 's': (now - datetime.timedelta(hours=48)).strftime('%Y-%m-%dT%H:00:00Z'), 'e': now.strftime('%Y-%m-%dT%H:%M:%SZ')}
try:
    j = requests.post('https://api.cloudflare.com/client/v4/graphql', headers=H, json={'query': q, 'variables': v}, timeout=60).json()
    rows = j['data']['viewer']['accounts'][0]['aiInferenceAdaptiveGroups']
    per_day = {}
    for r in rows:
        h, m, n = r['dimensions']['datetimeHour'], r['dimensions']['modelId'], r['sum']['totalNeurons']
        per_day[h[:10]] = per_day.get(h[:10], 0) + n
        print(f'{h}  {m:45s} {n:8.0f}')
    print('NEURONS PER UTC DAY:', json.dumps({k: round(v) for k, v in per_day.items()}))
except Exception as e:
    print('usage history not readable with this token:', str(e)[:200], str(j)[:300] if 'j' in dir() else '')
