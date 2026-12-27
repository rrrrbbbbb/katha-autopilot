import os, requests, json
key = os.environ['GEMINI_API_KEY'].strip()
ms = requests.get(f'https://generativelanguage.googleapis.com/v1beta/models?key={key}&pageSize=300', timeout=60).json().get('models', [])
vid = [(m['name'], m.get('supportedGenerationMethods')) for m in ms if any(w in m['name'] for w in ('veo', 'omni', 'video'))]
print('video models:', vid)
for name, meth in vid:
    n = name.split('/')[-1]
    for method in (meth or ['predictLongRunning', 'generateContent']):
        if method not in ('predictLongRunning', 'generateContent'): continue
        body = ({'instances': [{'prompt': 'a lotus flower slowly opening, miniature painting style'}], 'parameters': {'durationSeconds': 4}} if method == 'predictLongRunning'
                else {'contents': [{'parts': [{'text': 'Generate a 4 second video: a lotus flower slowly opening, miniature painting style'}]}]})
        r = requests.post(f'https://generativelanguage.googleapis.com/v1beta/models/{n}:{method}?key={key}', json=body, timeout=120)
        print(n, method, r.status_code, r.text[:300].replace('\n', ' '))
