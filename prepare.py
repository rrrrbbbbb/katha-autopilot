"""Nightly pre-production for the next Reels (the standard way since 27 Dec):
  1. plan the cast and a story-wise motion prompt per picture (cast.py)
  2. design each character once (characters/) and paint every scene from those designs -> manual_images/<id>/
  3. list the pictures still to animate -> the workflow animates them with free Wan 2.2 (i2v.py) -> manual_clips/<id>/
  4. the workflow then makes a dry run of each story, so ready/<id>-hi.mp4 is the exact video that will post

    python prepare.py [--n 2]   -> prints a JSON list of {"story": id, "n": picture number} to animate
"""
import os, sys, json, glob, shutil, zlib, argparse
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)


def main(n):
    import cast, images
    from motionkit import upcoming
    cfg = json.load(open(f'{ROOT}/config.json', encoding='utf-8'))
    todo = []
    look = cfg.get('look', 'miniature'); style = cfg.get(f'style_prompt_{look}', cfg['style_prompt'])
    for story in upcoming(n):
        sid = story['id']; sp = f'{ROOT}/auto_stories/{sid}.json'
        keep = f'{ROOT}/manual_images/{sid}'
        try:
            cast.plan(story, print)
            if os.path.exists(sp): json.dump(story, open(sp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
            if look != 'miniature':   # cinematic 3D: design here, each scene is painted + animated on free HF GPUs by the matrix (scene.py)
                import scene
                scene.design(story)
                if story.get('cast_painted') != look:
                    shutil.rmtree(keep, ignore_errors=True); shutil.rmtree(f'{ROOT}/manual_clips/{sid}', ignore_errors=True)
                    for f in glob.glob(f'{ROOT}/ready/{sid}-*.mp4'): os.remove(f)
                    story['cast_painted'] = look
                    if os.path.exists(sp): json.dump(story, open(sp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
            elif story.get('cast_painted') != look:   # (re)paint when not yet painted in the current look
                refs = cast.refs_for(story, style)
                work = f'{ROOT}/out/prep-{sid}'; shutil.rmtree(work, ignore_errors=True)
                imgs = images.make(story['prompts'], style, work, zlib.crc32(sid.encode()) % 100000, 'flux', print, '', strict=True, refs=refs)
                shutil.rmtree(keep, ignore_errors=True); os.makedirs(keep)
                for i, p in enumerate(imgs): shutil.copy(p, f'{keep}/{i + 1:02d}.jpg')
                shutil.rmtree(f'{ROOT}/manual_clips/{sid}', ignore_errors=True)   # old clips belong to the old pictures
                for f in glob.glob(f'{ROOT}/ready/{sid}-*.mp4'): os.remove(f)
                story['cast_painted'] = look
                if os.path.exists(sp): json.dump(story, open(sp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        except Exception as e:
            print(f'{sid}: pre-production stopped ({str(e)[:200]}); it will be made the usual way at post time'); continue
        kit = f'{ROOT}/motion_kit/{sid}'; os.makedirs(kit, exist_ok=True)
        json.dump(story['motion'], open(f'{kit}/motion.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        cast.storyboard(story, kit)
        have = {os.path.basename(c)[:2] for c in glob.glob(f'{ROOT}/manual_clips/{sid}/*.mp4')}
        todo += [{'story': sid, 'n': k + 1} for k in range(len(story['prompts'])) if f'{k + 1:02d}' not in have]
    return todo


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--n', type=int, default=2)
    todo = main(ap.parse_args().n)
    print('TODO=' + json.dumps(todo))
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a') as f:
            f.write(f"todo={json.dumps(todo)}\nstories={json.dumps(sorted({t['story'] for t in todo}) or [])}\n")
