"""ONE CLICK: pick the next story -> paintings -> voice -> music -> video -> post to YouTube + Instagram.
python pipeline/run.py [--story ID] [--dry-run] [--offline IMG_DIR]"""
import os
import argparse, glob, json, os, sys, datetime, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import images, voice, audio, render, youtube, instagram, writer

ROOT = os.path.dirname(os.path.abspath(__file__))
log = lambda *a: print(*a, flush=True)


def load_stories():
    out = []
    for f in sorted(glob.glob(f'{ROOT}/week*.json')) + sorted(glob.glob(f'{ROOT}/auto_stories/*.json')):
        d = json.load(open(f, encoding='utf-8')); out += d if isinstance(d, list) else [d]
    for s in out:
        assert len(s['lines_hi']) == len(s['lines_en']) == len(s['shots']), f"{s['id']}: lines and shots must have the same length"
        assert max(s['shots']) < len(s['prompts']), f"{s['id']}: shot index past the prompts"
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--story', default='')
    ap.add_argument('--dry-run', action='store_true', help='make the video but do not post')
    ap.add_argument('--offline', default='', help='test mode: use images from this folder and a silent voice')
    a = ap.parse_args()
    cfg = json.load(open(f'{ROOT}/config.json', encoding='utf-8'))
    if os.environ.get('VOICE_HI'): cfg['voice_hi'] = os.environ['VOICE_HI']   # test another voice
    if os.environ.get('LIVING') in ('0', '1'): cfg['living'] = os.environ['LIVING'] == '1'
    if os.environ.get('LOOK'): cfg['look'] = os.environ['LOOK']   # test another look (e.g. pichwai)
    if cfg.get(f"style_prompt_{cfg.get('look')}"): cfg['style_prompt'] = cfg[f"style_prompt_{cfg['look']}"]
    if cfg.get('look') == 'pichwai': cfg['dust'] = False
    if cfg.get('instagram_user_id') and not os.environ.get('IG_USER_ID'): os.environ['IG_USER_ID'] = str(cfg['instagram_user_id'])
    state_path = f'{ROOT}/posted.json'; state = json.load(open(state_path))
    stories = load_stories(); done = {p['id'] for p in state['posted']}
    if a.story == '__delete__':
        import cleanup; cleanup.run(log); return
    if a.story == '__cftest__':
        import cftest; cftest.run(log); return
    if a.story == '__writetest__':   # write the next story without saving it, to check the writer
        s, sd = writer.new_story(ROOT, {s['id'] for s in stories}, next((s for s in stories if s['id'] == '012-markandeya'), stories[0]), tuple(cfg.get('writer_models', ['gemini-3.6-flash'])), log)
        log(json.dumps(s, ensure_ascii=False, indent=1)); return
    if a.story == '__gemtest__':
        import gemimg; gemimg.test(log); return
    if a.story == '__branding__':
        import branding; branding.make(log); return
    if a.story:
        story = next(s for s in stories if s['id'] == a.story)
    else:
        today = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=5, minutes=30)).date().isoformat()   # IST
        left = [s for s in stories if s['id'] not in done and s.get('post_on', '') <= today]
        left.sort(key=lambda s: s.get('priority', ''), reverse=True)   # newest trend first
        left.sort(key=lambda s: 0 if s.get('post_on') else (1 if s.get('priority') else 2))   # dated, then trending (trends.py), then the rest   # a story dated for today (or overdue) goes first
        due_topic = writer.due_topic(ROOT, today)
        if due_topic and not any(s.get('post_on') for s in left):
            left = []   # a festival topic is due today: write it now
        retry = [p['id'] for p in state['posted'] if (p.get('instagram_error') and not p.get('instagram') and p.get('youtube'))
                 or (p.get('youtube_error') and not p.get('youtube') and p.get('instagram'))]
        retry = [s for s in stories if s['id'] in retry]
        if retry:   # a reel that reached YouTube but not Instagram goes to Instagram first
            story = retry[0]; log(f"Retrying the platform that failed for {story['id']}")
        elif left:
            story = left[0]
        elif cfg.get('auto_write', True):
            log('Story bank empty: writing a new story automatically')
            story, seed = writer.new_story(ROOT, {s['id'] for s in stories}, next((s for s in stories if s['id'] == '012-markandeya'), stories[0]), tuple(cfg.get('writer_models', ['gemini-3.6-flash', 'gemini-2.5-flash'])), log)
            os.makedirs(f'{ROOT}/auto_stories', exist_ok=True)
            json.dump(story, open(f"{ROOT}/auto_stories/{story['id']}.json", 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
            if seed:
                up = f'{ROOT}/topics_used.json'; used = json.load(open(up)) if os.path.exists(up) else []
                used.append({'topic': seed['topic'], 'id': story['id']}); json.dump(used, open(up, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
        else:
            sys.exit('No stories left! Add a new week file (ask Claude for next week\'s batch).')
    lang = cfg.get('language', 'hi')
    log(f'== {story["id"]} ({lang}) | {len(stories) - len(done) - (0 if a.story else 1)} stories left after this one')
    work = f'{ROOT}/out/{story["id"]}-{lang}'; os.makedirs(work, exist_ok=True)

    # a reel the user already reviewed (made by a dry run) is posted exactly as seen (delete ready/ to re-make it, e.g. when clips arrive)
    ready = f'{ROOT}/ready/{story["id"]}-{lang}.mp4'
    use_ready = os.path.exists(ready) and not a.dry_run and not a.offline
    if use_ready:
        log(f'1-4/5: posting the reviewed video ready/{os.path.basename(ready)}')
        lines = story[f'lines_{lang}']; video = ready
    else:
        # 1 · paintings
        manual = sorted(f for f in glob.glob(f'{ROOT}/manual_images/{story["id"]}/*') if f.lower().endswith(('.jpg', '.jpeg', '.png', '.webp')))
        if a.offline:
            imgs = sorted(glob.glob(f'{a.offline}/*'))[:len(story['prompts'])]
        elif len(manual) >= len(story['prompts']):
            log(f'1/5 paintings: using your {len(manual)} uploaded pictures from manual_images/{story["id"]}')
            imgs = images.fit_manual(manual[:len(story['prompts'])], f'{work}/img')
        else:
            log('1/5 paintings (Pollinations)')
            import zlib; seed = zlib.crc32(story['id'].encode()) % 100000
            try:
                if a.dry_run: images._off.add('cf9')   # samples: no 9B cover
                imgs = images.make(story['prompts'], cfg['style_prompt'], f'{work}/img', seed, cfg.get('image_model', 'flux'), log,
                                   (cfg.get('image_model_paid', '') if cfg.get('pollinations_paid') else ''), strict=not a.offline)   # dry runs too: small 4B pictures keep the free allowance for real posts
            except images.QualityUnavailable as e:
                log(f'  STOP: {e}. Nothing posted; the next scheduled check will try again.'); return
            if not a.dry_run:   # keep the finished pictures, so a retry after any later error never spends the free allowance again
                import shutil; keep = f'{ROOT}/manual_images/{story["id"]}'; os.makedirs(keep, exist_ok=True)
                for i, p in enumerate(imgs): shutil.copy(p, f'{keep}/{i + 1:02d}.jpg')
        # 2 · voice
        log('2/5 voice')
        lines = story[f'lines_{lang}']
        vpath, times, dur = voice.make(lines, cfg[f'voice_{lang}'], cfg.get('voice_rate', '+0%'), f'{work}/voice', offline=bool(a.offline) and not os.environ.get('VOICE'), log=log, speed=cfg.get('gemini_tempo_short', 1.05) if str(cfg[f'voice_{lang}']).startswith('gemini:') else cfg.get(f'voice_speed_{lang}', 1.0), style='short')
        # 3 · soundtrack (cuts = where the painting changes)
        log('3/5 soundtrack')
        cuts = [times[i][0] - 0.1 for i in range(1, len(story['shots'])) if story['shots'][i] != story['shots'][i - 1]]
        mix = audio.mix(vpath, dur, cuts, [times[-2][0] if len(times) > 1 else 0.5], f'{work}/mix.wav')
        # 4 · video
        log('4/5 video')
        video = f'{work}/{story["id"]}-{lang}.mp4'
        render.DUST = cfg.get('dust', True); render.TOP_CAPS = cfg.get('caption_top', False); render.PARALLAX = cfg.get('parallax', False); render.LIVING = cfg.get('living', False); render.SCENE_TEXT = story.get('prompts', []); render.CLIPS = {int(os.path.basename(c)[:2]) - 1: c for c in glob.glob(f'{ROOT}/manual_clips/{story["id"]}/[0-9][0-9]*.mp4')}; render.COVER_TITLE = cfg.get('cover_title', True); render.FRAME = cfg.get('look') == 'pichwai'; render.PART = (story['part'], story.get('parts')) if story.get('part') else None; render.CAP_Y = cfg.get('caption_y', render.CAP_Y)
        if render.FRAME: render.CAP_Y = 1610
        render.render(imgs, story['shots'], times, dur, lines, lang, ROOT, mix, video, cfg.get('handle', ''), log, story.get(f'title_{lang}', ''))
        log(f'   video ready: {video} ({os.path.getsize(video) / 1e6:.1f} MB, {dur:.1f}s)')
        try:  # a preview sheet of the scenes, saved in the repository so it can be checked without downloading the video
            import subprocess
            os.makedirs(f'{ROOT}/previews', exist_ok=True)
            subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', video, '-vf', f'fps=10/{dur:.2f},scale=216:-1,tile=5x2', '-frames:v', '1', '-q:v', '4',
                            f"{ROOT}/previews/{story['id']}.jpg"], check=True)
        except Exception as e:
            log(f'   preview skipped: {e}')

    # 5 · post
    title = story[f'title_{lang}']; tags = story[f'tags_{lang}']
    if isinstance(tags, list): tags = ' '.join('#' + str(t).lstrip('#').replace(' ', '') for t in tags)   # the writer sometimes returns a list
    src = ' · '.join(story.get('sources', []))
    desc = f"{title}\n\n{' '.join(lines)}\n\n{cfg.get('description_footer_' + lang, '')}\n\n{'स्रोत' if lang == 'hi' else 'Source'}: {src}\n\n{tags}"
    caption = f"{title}\n\n{cfg.get('description_footer_' + lang, '')}\n\n{tags}"
    yt_loc = None
    if lang == 'hi' and cfg.get('seo', True):   # search-friendly titles, descriptions, tags and captions (seo.py)
        try:
            import seo as seomod
            sp = f"{ROOT}/auto_stories/{story['id']}.json"
            sb = seomod.ensure(story, sp if os.path.exists(sp) else None, log)
            title, desc, seo_tags, yt_loc = seomod.youtube_meta(story, lines, cfg, sb)
            caption = seomod.instagram_caption(story, cfg, sb)
            tags = ' '.join('#' + t.replace(' ', '\u00a0') for t in seo_tags)   # kept whole below
        except Exception as e:
            log(f'   seo skipped: {str(e)[:150]}')
    rec = {'id': story['id'], 'lang': lang, 'date': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='minutes')}
    ok = False
    if a.dry_run or a.offline:
        if a.dry_run and os.environ.get('GITHUB_ACTIONS'):   # keep the finished reel in the repo so it can be reviewed before posting
            try:
                import shutil; os.makedirs(f'{ROOT}/previews', exist_ok=True); shutil.copy(video, f'{ROOT}/previews/{story["id"]}.mp4')
                if story['id'] not in done:   # not posted yet: this exact video is what gets posted
                    os.makedirs(f'{ROOT}/ready', exist_ok=True); shutil.copy(video, f'{ROOT}/ready/{story["id"]}-{lang}.mp4')
            except Exception as e:
                log(f'   review copy skipped: {e}')
        if os.environ.get('GEMINI_API_KEY'):   # quick check that the story writer's key works
            try:
                pass
                for m in (cfg.get('writer_models') or ['gemini-2.5-flash']):
                    try: log(f'  gemini check {m}: ' + writer._gemini('Reply with JSON {"ok": true}.', m)[:40].strip())
                    except Exception as e: log(f'  gemini check {m} failed: {str(e)[:120]}')
            except Exception as e:
                log(f'  gemini check failed: {str(e)[:200]}')
        if youtube.configured():
            try: log(f'  youtube check: {youtube.check()}')
            except Exception as e: log(f'  youtube check failed: {str(e)[:200]}')
        if instagram.configured():
            try: log(f'  instagram check: would post to @{instagram.check()}')
            except Exception as e: log(f'  instagram check failed: {str(e)[:200]}')
        log('5/5 dry run: not posting'); return
    prev = next((p for p in reversed(state['posted']) if p['id'] == story['id']), {})
    if prev.get('youtube'):   # a retry for a platform that failed: don't upload to YouTube twice
        rec['youtube'] = prev['youtube']; ok = True; log(f"   youtube: already uploaded ({prev['youtube']})")
    elif cfg.get('youtube_evening_only') and (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=5, minutes=30)).hour < 13:
        rec['youtube_skipped'] = 'morning'; log('   youtube: skipped (YouTube gets one reel a day, in the evening)')
    elif cfg.get('post_youtube') and youtube.configured():
        try:
            yt_title = title if '#shorts' in title.lower() else f'{title} #Shorts'
            rec['youtube'] = youtube.upload(video, yt_title, desc, [t.lstrip('#').replace('\u00a0', ' ') for t in tags.split()], cfg.get('youtube_privacy', 'public'),
                                            cfg.get('youtube_category', '27'), cfg.get('ai_disclosure', True), log, yt_loc); ok = True
            if cfg.get('youtube_thumbnail', True):   # the title cover frame as the custom thumbnail
                try:
                    import subprocess
                    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', '0.4', '-i', video, '-frames:v', '1', '-q:v', '3', 'thumb.jpg'], check=True)
                    youtube.set_thumbnail(rec['youtube'], 'thumb.jpg'); log('   youtube: custom thumbnail set')
                except Exception as e: log(f'   youtube: thumbnail not set ({str(e)[:150]})')
                pls = cfg.get('youtube_playlists') or []
                pl = youtube.pick_playlist(' '.join(str(story.get(k, '')) for k in ('title_hi', 'title_en', 'tags_hi', 'tags_en')), pls)
                if pl:
                    try: youtube.add_to_playlist(rec['youtube'], pl['id']); rec['youtube_playlist'] = pl['id']; log(f"   youtube: added to playlist {pl['name']}")
                    except Exception as e: log(f'   youtube: playlist not set ({str(e)[:150]}) - re-authorize with the full youtube scope')
                q = story.get('comment_hi') or 'इस कथा से आपको क्या सीख मिली? कमेंट में ज़रूर बताइए 🙏'
                try: youtube.add_comment(rec['youtube'], q); log('   youtube: question comment posted')
                except Exception as e: log(f'   youtube: comment not posted ({str(e)[:150]})')
        except Exception as e:
            rec['youtube_error'] = str(e)[:300]; traceback.print_exc()
    else:
        log('   youtube: skipped (secrets not set)')
    if prev.get('instagram'):
        rec['instagram'] = prev['instagram']; log('   instagram: already posted')
    elif cfg.get('post_instagram') and instagram.configured():
        try:
            rec['instagram'] = instagram.upload(video, caption, cfg.get('instagram_api_version', 'v25.0'), cfg.get('ai_disclosure', True), log); ok = True
            if cfg.get('instagram_comment', True):   # extras: never stop the post if they fail
                try: instagram.comment(rec['instagram'], '👇 ' + (story.get('comment_hi') or story[f'lines_{lang}'][-1] + ' कमेंट में बताइए 🙏'), cfg.get('instagram_api_version', 'v25.0')); log('   instagram: question comment added')
                except Exception as e: log(f'   instagram comment skipped: {str(e)[:120]}')
            if cfg.get('instagram_story', True):
                try: rec['instagram_story'] = instagram.story(video, cfg.get('instagram_api_version', 'v25.0'), cfg.get('ai_disclosure', True), log)
                except Exception as e: log(f'   instagram story skipped: {str(e)[:120]}')
        except Exception as e:
            rec['instagram_error'] = str(e)[:300]; traceback.print_exc()
    else:
        log('   instagram: skipped (secrets not set)')
    if ok or not (youtube.configured() or instagram.configured()):
        state['posted'] = [p for p in state['posted'] if p is not prev] + [rec]; json.dump(state, open(state_path, 'w'), indent=1, ensure_ascii=False)
    log(json.dumps(rec, ensure_ascii=False))
    if not ok and (youtube.configured() or instagram.configured()):
        sys.exit('Posting failed on every platform (see errors above). The story will be retried next run.')


if __name__ == '__main__':
    main()
