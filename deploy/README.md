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
- **Recommended: t4g.medium** (2 vCPU, 4 GB, ARM): about **$25/month**, or t3.medium (x86) about $30/month.
- **Disk:** 30 GB gp3 (about $2.40/month). The backend image is 3.7 GB (the Python environment is 2.0 GB, of
  which CPU-only PyTorch for CLIP is 0.7 GB; no CUDA), the CLIP/MiniLM weights add 1.3 GB, and Docker's build
  cache adds a few GB more while building on the server.
- **Public IP:** AWS charges for every public IPv4 address, about $3.60/month.
- **Tips:** keep the server's default **rule-based** tips (`LLM_PROVIDER=template`). A local LLM (Ollama with
  llama3.2:3b) needs about 2.5 GB more, so a t4g.large (8 GB, about $49/month), and the first tip after a
  restart takes about 60 s while the model loads.
- **Expected speed:** 10-20 s per analysis on a laptop CPU once warm; a 2-vCPU server will be a bit slower.

Rough total: **about $31/month** (t4g.medium + disk + IP). Stop the instance when you're not demoing it.

## 2. AWS account and EC2 server (you)
1. Create an AWS account, turn on MFA for the root user, and set a **billing alarm** (Billing -> Budgets,
   e.g. $40/month) before launching anything.
2. EC2 -> Launch instance: **Ubuntu 24.04 LTS (arm64)**, type **t4g.medium**, 30 GB gp3, a new key pair
   (download the .pem and keep it private).
3. Security group: allow **22** (SSH) from your IP only, and **80 + 443** from anywhere. Nothing else
   (not 8000: the API is only reachable through Caddy).
4. Allocate an **Elastic IP** and attach it to the instance, so the address (and the HTTPS name below)
   doesn't change when the server restarts.
5. Connect: `ssh -i your-key.pem ubuntu@<elastic-ip>`.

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
- Billing alarm set; stop the instance when not in use (you still pay for the disk and the IP).
- No AWS keys on the server or in the repository: nothing here needs them.
- `.env` stays on the server only (never commit it).
- Uploads are deleted after each job, and anything older than an hour is cleaned up.
