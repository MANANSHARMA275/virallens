# Deploying ViralLens (your steps)

The plan: the **backend** (API, worker, Postgres, Redis, Caddy for HTTPS) on one AWS EC2 server, and the
**website** on Vercel. Everything below needs your own accounts, so these are the steps for you to do.
Prices are rough on-demand figures for us-east-1 in late 2026: check the AWS pricing page, I'm not certain
they are current.

## 1. How big a server?
Measured with `docker stats` on the full stack (5 Dec, after 3 analyses + 1 compare):

| Container | Memory |
| --- | --- |
| worker (CLIP + MiniLM + LightGBM loaded) | 1.32-1.40 GB |
| api | 158 MB |
| postgres | 32 MB |
| redis | 6 MB |
| website (runs on Vercel instead) | 46 MB |

About **1.6 GB** for the backend, plus ~0.5 GB for Ubuntu and Docker, plus peaks while a video is decoded.
- **Recommended: a 4 GB server.** On a new account's Free plan that is **c7i-flex.large** (x86, section 1b);
  on a Paid plan **t4g.medium** (2 vCPU, 4 GB, ARM, about **$25/month**) or t3.medium (x86, about $30/month).
- **Disk: an EBS root volume of at least 30 GB gp3** (about $2.40/month; the launch page's default of 8 GB is
  too small). Ubuntu takes ~5 GB, the backend image 3.7 GB (Python environment 2.0 GB, of which CPU-only
  PyTorch is 0.7 GB; no CUDA), Docker's build cache ~5.5 GB while building on the server, the CLIP/MiniLM
  weights 1.3 GB, plus room for logs and the next build.
- **Public IP:** AWS charges for every public IPv4 address, about $3.60/month.
- **Tips:** keep the server's default **rule-based** tips (`LLM_PROVIDER=template`). A local LLM (Ollama with
  llama3.2:3b) needs about 2.5 GB more, so a t4g.large (8 GB, about $49/month), and the first tip after a
  restart takes about 60 s while the model loads.
- **Expected speed:** 10-20 s per analysis on a laptop CPU once warm; a 2-vCPU server will be a bit slower.

Rough total: **about $31/month** (t4g.medium + disk + IP). Stop the instance when you're not demoing it.

## 1b. New AWS account? The Free plan and which server fits
New AWS accounts (since July 2025) choose a **Free plan** or a **Paid plan**. The Free plan gives **$100 in
credits at sign-up and up to $100 more** for trying services (up to $200), for **6 months or until the
credits run out**, whichever comes first.
- **Instance types allowed on the Free plan** (AWS's "Free tier eligible" list): t3.micro, t3.small,
  t4g.micro, t4g.small, t8i.micro, t8i.small, t9g.micro, t9g.small, **c7i-flex.large**, m7i-flex.large.
  Check the current list yourself:
  `aws ec2 describe-instance-types --filters Name=free-tier-eligible,Values=true --query "InstanceTypes[].InstanceType"`
- **t4g.medium is not on that list.** AWS's pages don't say in one sentence that the Free plan refuses it,
  but they say the Free plan is "limited from accessing a subset of AWS services and offerings"; expect the
  launch to be refused until you upgrade to the Paid plan.
- **Measured on a t4g.small (2 GB, Arm) with the 4 GB swap file, 6 Dec:** it works for a demo with few
  visitors. Build 4 min (peak 736 MB RAM); an analysis 12.4 s on the worker; the idle worker keeps part of
  its models in swap. The live server runs on this; a 4 GB machine is still the comfortable choice.
- **Which one fits ~1.65 GB:** the *.small types have 2 GB, which is too tight (1.65 GB for the app + about
  0.5 GB for Ubuntu and Docker; the swap file would make every analysis crawl). The smallest eligible type
  with room is **c7i-flex.large: 2 vCPU, 4 GB, x86 (Intel)**. m7i-flex.large (8 GB, x86) only if you want a
  local LLM later.
- **x86, not ARM:** the image builds for the server's own architecture by itself; the Dockerfile pins the
  ffmpeg 9.1 build for both (arm64 and amd64, each with its own checksum). Because x86 ffmpeg may round
  differently from the Mac's ARM build, the last step (section 10) runs the parity test **on the server**.
- On the EC2 launch page choose **Ubuntu 24.04 LTS (x86_64)** for c7i-flex.large (arm64 is only for t4g).
- The credits pay for the instance, its disk and its public IP. **When the Free plan ends (6 months or the
  credits are used up) AWS suspends the account; after 90 days without upgrading it is erased.** Upgrade to
  the Paid plan before then if you want to keep the server, or download anything you need.

## 2. AWS account and EC2 server (you)
1. Create an AWS account and turn on MFA for the root user.
2. **Before launching anything, two budget alerts** (Billing and Cost Management -> Budgets -> Create budget
   -> "Monthly cost budget"): one at **$10** and one at **$25**, each emailing you at 80% of the actual
   amount and at 100% of the forecast. On the Free plan the credits pay first, so an alert means real money
   or credits running out fast. (Budgets are checked a few times a day, not instantly.)
3. EC2 -> Launch instance: **Ubuntu 24.04 LTS** (x86_64 for c7i-flex.large, arm64 for t4g), the instance type
   from section 1/1b, **storage: 30 GB gp3** (change it from the default 8 GB), a new key pair
   (download the .pem and keep it private).
4. Security group: allow **22** (SSH) from your IP only, and **80 + 443** from anywhere. Nothing else
   (not 8000: the API is only reachable through Caddy).
5. Allocate an **Elastic IP** and attach it to the instance, so the address (and the HTTPS name below)
   doesn't change when the server restarts.
6. Connect: `ssh -i your-key.pem ubuntu@<elastic-ip>`.

## 3. Code, models and setup on the server
```bash
git clone https://github.com/MANANSHARMA275/virallens.git && cd virallens
bash deploy/setup.sh            # Docker, 4 GB swap, firewall, .env with a random DB password
exit                            # log out and in again so the docker group applies
```
**Models are not in git** (`models/` is ignored). Copy the trained bundle (14 MB) from your Mac:
```bash
# on your Mac, from the project folder
rsync -avz -e "ssh -i your-key.pem" models/serving ubuntu@<elastic-ip>:~/virallens/models/
```
The CLIP and MiniLM weights (1.3 GB) download by themselves on the worker's first start (into
`models/hf-cache`), which takes a few minutes.

## 4. HTTPS without buying a domain
The website on Vercel is served over HTTPS, and browsers **block** an HTTPS page from calling an `http://`
API ("mixed content"). So the API needs HTTPS too, and Let's Encrypt only issues certificates for names, not
bare IPs. Free trick: **sslip.io** turns any IP into a name. For Elastic IP `3.91.12.34` the name is
`3-91-12-34.sslip.io`, and it already points at your server.

In `~/virallens/.env` on the server set:
```
API_DOMAIN=3-91-12-34.sslip.io
WEB_ORIGINS=https://<your-project>.vercel.app
LLM_PROVIDER=template
```
Caddy (see `deploy/Caddyfile`) gets and renews the certificate by itself when ports 80 and 443 are open.
If you later buy a domain, point an `api.` record at the Elastic IP and change `API_DOMAIN`.

## 5. Start the backend
```bash
docker compose -f docker-compose.yml -f deploy/docker-compose.prod.yml up -d --build api worker caddy
docker compose ps                                   # all healthy after a few minutes
curl https://3-91-12-34.sslip.io/health             # {"status":"ok", ...}
docker stats --no-stream                            # check memory
```

## 6. Website on Vercel (you)
1. Sign in to Vercel **with GitHub** and import the `virallens` repository.
2. **Root directory:** `web`. Framework: Next.js (detected).
3. **Environment variable** (Production and Preview): `NEXT_PUBLIC_API_URL=https://3-91-12-34.sslip.io`.
   It is baked in at build time, so **redeploy** after changing it.
4. Deploy. The production build refuses placeholder numbers (`"placeholder": true` in site.json), so a
   real `web/src/data/site.json` must be committed (it is).
5. Put the Vercel URL into `WEB_ORIGINS` on the server (step 4) and restart: `docker compose up -d api`.
   Otherwise the browser's CORS check blocks the calls.

## 7. Upload size: why it works, and what not to change
- The browser sends videos **straight to the API**, not through Vercel. Vercel's functions accept only
  about 4.5 MB per request, so never route uploads through a Next.js API route.
- Caddy accepts up to 210 MB per request (a compare = two 100 MB videos); the API itself enforces 100 MB per
  video and 5-90 seconds.
- The API limits each visitor IP to 10 analyses per hour (`RATE_LIMIT_PER_HOUR`, a compare counts 2).

**Why the API trusts only Caddy (rate limit safety).** Behind Caddy every request reaches the API *from
Caddy*, so without help all visitors would share one IP and one limit. Proxies solve this with the
`X-Forwarded-For` header ("the real visitor is 1.2.3.4"). But any visitor can also *send* that header, so
trusting it from everyone (`--forwarded-allow-ips "*"`) would let someone dodge the limit by sending a new
fake IP with each request. So:
- Caddy has a fixed address on the Docker network, `172.28.0.10` (`deploy/docker-compose.prod.yml`).
- uvicorn runs with `--proxy-headers --forwarded-allow-ips 172.28.0.10`: it reads the header only on
  requests coming from that address and ignores it from anyone else.
- Caddy doesn't pass on a visitor's own `X-Forwarded-For`: it writes the address it really saw.
- Locally (no Caddy) the API runs with `--no-proxy-headers`: the header is never trusted.
If you ever change the network or put another proxy (e.g. a load balancer) in front, update the address.

## 8. ffmpeg: the same version as training
The training features were computed with **ffmpeg 9.1** on the Mac. Debian's own ffmpeg is 7.1, whose
scaler gives slightly different pixels (parity test in Docker: predictions off by 0.007 on average). So the
image installs a **static ffmpeg 9.1 build** (BtbN/FFmpeg-Builds), pinned to one dated release and checked
with sha256 inside the Dockerfile, for both arm64 and amd64. If the download fails or the checksum doesn't
match, the build fails; it never falls back to Debian's ffmpeg. With 9.1 the parity test inside Docker
passes like on the Mac (mean 0.0047, max 0.022; 6 Dec).
- **If a build fails with a 404 on the ffmpeg download:** BtbN deletes old dated releases after a few weeks.
  Pick a newer `autobuild-...` release that still has an `n9.1` build, copy its two checksums
  (`linuxarm64` and `linux64` lines) from that release's `checksums.sha256` into the Dockerfile's `ARG`s,
  and rebuild.
- The parity test is run on the server itself as the last deploy step (section 10).

## 9. Costs and safety checklist
- Budget alerts at $10 and $25 set (section 2).
- **Stop the instance when you're not demoing it.** EC2 console -> Instances -> select it -> Instance state ->
  **Stop** (not Terminate: that deletes it). Start it again the same way; the Elastic IP, the sslip.io name,
  the disk and the containers (`restart: unless-stopped`) come back by themselves in a few minutes. While
  stopped you pay only for the 30 GB disk (~$2.40/month) and the Elastic IP (~$3.60/month). From a terminal
  with the AWS CLI: `aws ec2 stop-instances --instance-ids i-...` / `aws ec2 start-instances --instance-ids i-...`.
- No AWS keys on the server or in the repository: nothing here needs them.
- `.env` stays on the server only (never commit it).
- Uploads are deleted after each job, and anything older than an hour is cleaned up.

## 10. Last step: run the parity test ON the server
The server can compute features slightly differently from the Mac (x86 vs ARM, another CPU's maths
library), so check it there, once, with a small **parity kit**: 10 validation videos (15 MB), the features
and predictions training stored for them, and their titles/descriptions. A permanent copy lives on the Mac
in `parity-kit/` (git-ignored), so this check still works after `data/videos` is deleted to free disk space.
```bash
# 1. on your Mac, from the project folder: copy the kit over (build it only if parity-kit/ is missing;
#    building needs data/videos)
# uv run --no-sync python -m virallens.parity_kit build parity-kit
rsync -avz -e "ssh -i your-key.pem" parity-kit ubuntu@<elastic-ip>:~/

# 2. on the server, in ~/virallens: run the test inside the worker image (installs pytest for this run only)
docker compose -f docker-compose.yml -f deploy/docker-compose.prod.yml run --rm --no-deps --user root \
  -e PARITY_DATA=/kit -v "$HOME/parity-kit:/kit:ro" -v "$PWD/tests:/app/tests:ro" worker \
  sh -c "uv pip install -q --python /opt/venv/bin/python pytest && \
         python -m pytest -m slow -s -q -p no:cacheprovider tests/test_serving_skew.py"

# 3. delete the kit from the server (other people's videos and text); keep the Mac copy, never commit it
rm -rf ~/parity-kit                     # on the server
```
On the Mac, the same check without data/videos: `PARITY_DATA=parity-kit uv run pytest -m slow -s -q tests/test_serving_skew.py`.
Pass = `5 passed` and a mean prediction difference <= 0.005 (on the Mac and in Docker on the Mac: 0.0047).
If it fails, don't go live: note which test failed and the printed differences, and compare with the Mac.

## 11. Pushing to GitHub from your Mac (Manan)
Claude doesn't push; you do, from your own Terminal. This Mac has an old GitHub login stored without the
`workflow` permission, so skip the stored login for this one command and use your token:
```bash
cd ~/projects/virallens
git -c credential.helper= push origin main
#   Username: MANANSHARMA275
#   Password: <your personal access token>   (not your GitHub password)
```
The token needs the **repo** and **workflow** scopes (classic token), or for a fine-grained token: this
repository, Contents: read and write, Workflows: read and write. Then check CI (no login needed):
`curl -s "https://api.github.com/repos/MANANSHARMA275/virallens/actions/runs?per_page=1"`.
