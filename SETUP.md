# Katha Autopilot: setup guide

Once set up, this runs by itself **twice a day (7:00 and 19:00 IST)**. Each run:

1. picks the next story from `week01.json`
2. makes 8 paintings (Pollinations, free)
3. records the Hindi voice (Microsoft Edge voices, free)
4. renders the reel with slow camera moves, captions, music and sound effects
5. posts it to YouTube Shorts and Instagram Reels

You can also start it any time with the **Run workflow** button. Setup takes about 1–1.5 hours, once.

---

## Part A · GitHub (10 min)

1. Create a free account at https://github.com.
2. Click **+ → New repository**.
   - Name: `katha-autopilot`
   - Choose **Private**
   - Click **Create repository**.
3. On the new repository page, click **uploading an existing file**. Drag in **everything** from the unzipped `katha-autopilot` folder, then click **Commit changes**.
   - The `.github` folder is hidden on Mac: press Cmd + Shift + . in Finder to show it.
   - If it still doesn't upload, click **Add file → Create new file**, type the name `.github/workflows/autopilot.yml`, paste in that file's text, and commit.
4. Go to **Settings → Actions → General → Workflow permissions**, choose **Read and write permissions**, and click **Save**. This lets the pipeline remember which stories it has already posted.

## Part B · First test, without posting (10 min)

1. Open the **Actions** tab and click **Katha Autopilot → Run workflow**.
2. Tick **Only make the video, do not post**, then click **Run workflow**.
3. After about 10–15 minutes, open the finished run. Scroll to **Artifacts**, download `video-1` and watch it.
4. Optional: create a free Pollinations account at https://auth.pollinations.ai to get faster image generation with no watermark. Add the token as a secret named `POLLINATIONS_TOKEN` (see Part C, step 7 for how to add secrets).

## Part C · YouTube (30 min)

1. Create your channel: open YouTube while signed in to Google, then go to your profile picture → **Create a channel**.
2. Go to https://console.cloud.google.com and create a new project called `katha-autopilot`.
3. Go to **APIs & Services → Library**, search for **YouTube Data API v3**, and click **Enable**.
4. Go to **OAuth consent screen** (Google Auth Platform):
   - Choose **External**, enter an app name and your email.
   - Under **Audience**, add your own Gmail as a test user.
   - Then click **Publish app** so the app is "In production". If you skip this, the connection stops working after 7 days.
5. Go to **Credentials → Create credentials → OAuth client ID → Web application**.
   - Under **Authorized redirect URIs**, add `https://developers.google.com/oauthplayground`.
   - Create it, then copy the **Client ID** and **Client secret**.
6. Open https://developers.google.com/oauthplayground:
   - Click the ⚙️ icon, tick **Use your own OAuth credentials**, and paste the Client ID and secret.
   - In the box on the left, type `https://www.googleapis.com/auth/youtube.upload` and click **Authorize APIs**.
   - Choose your channel. If Google warns the app is unverified, click **Advanced → Go to app**, then **Allow**.
   - Click **Exchange authorization code for tokens** and copy the **Refresh token**.
7. In GitHub, go to your repository → **Settings → Secrets and variables → Actions → New repository secret**. Add three secrets:
   - `YT_CLIENT_ID`
   - `YT_CLIENT_SECRET`
   - `YT_REFRESH_TOKEN`
8. **Important: the YouTube audit.** Google locks videos uploaded through a new API project as **private** until the project passes a free compliance audit. Apply here: https://support.google.com/youtube/contact/yt_api_form
   - Until you're approved, set `"post_youtube": false` in `config.json`.
   - In the meantime, upload to YouTube from your phone using the video from each run's Artifacts. Instagram keeps posting automatically.

## Part D · Instagram (15 min, no Facebook Page needed)

1. In the Instagram app: **Settings → Account type and tools → Switch to professional account** (Creator is fine).
2. Go to https://developers.facebook.com → **My Apps → Create app**. Name it "Chitra Puran Autopilot". For the use case, pick **Manage messaging & content on Instagram**. Finish creating the app.
3. In the app's left menu open **Instagram → API setup with Instagram login**.
4. Under **Generate access tokens**, tap **Add account** and log in to your Instagram account. (If it says the account has no role: **App roles → Roles → Add People → Instagram Tester**, then accept the invite in Instagram under **Settings → Website permissions → Apps and websites → Tester invites**, and try again.)
5. Tap **Generate token** next to your account, tick the box, and copy the long token (it starts with `IG`).
6. In GitHub, add the secret `IG_ACCESS_TOKEN` with that token. `IG_USER_ID` is not needed.

The token lasts about 60 days; the workflow log will say when it stops working, and you generate a new one the same way.

## Part E · Go live

Go to **Actions → Katha Autopilot → Run workflow**, leave the box unticked, and click **Run workflow**. Check that the reel appears on Instagram (and on YouTube once you're approved). From then on it runs every day at about 7:00 and 19:00 IST. GitHub sometimes starts scheduled runs a few minutes late.

---

## Day to day

- **What was posted:** `posted.json`
- **Stories left:** `stories/week01.json` holds 14 stories, which is 1 week at 2 a day. Before it runs out, ask Claude: *"make week 2 stories for my autopilot"*. Upload the new file into `week01.json`.
- **Switch to English:** set `"language": "en"` in `config.json`.
- **Add a watermark:** set `"handle": "@yourname"` in `config.json`.
- **Pause:** **Actions → Katha Autopilot → ⋯ → Disable workflow**.
- **If a run fails:** GitHub emails you. Open the run to see the error. The same story is tried again on the next run.

## Good to know

- Pollinations is free but limited. Anonymous use allows about 1 image every 15 seconds and may add a watermark (a free token removes both). Faces can vary between shots. Watch the first few videos.
- The voice uses Microsoft Edge's free online voices through the `edge-tts` library. It's an unofficial route, so if it ever stops working, the run fails and you get an email.
- Videos are labelled as AI-generated on both platforms (`"ai_disclosure": true`). This is honest, and the platforms ask for it.
- GitHub's free plan includes about 2,000 Actions minutes a month for private repositories. Each run takes about 10–15 minutes, so 60 runs a month fits.
