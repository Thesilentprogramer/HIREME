from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import shutil
from pathlib import Path
from typing import Any

from backend.config import get_settings
from backend.scrapers.platforms import KEYCHAIN_PLATFORMS
from backend.scrapers.fetch_client import FetchClient
from backend.scrapers.ports import DoctorChannelStatus, DoctorStatus

logger = logging.getLogger(__name__)

# Official package is GitHub-only — not on PyPI as "agent-reach"
AGENT_REACH_GIT = "https://github.com/Panniantong/agent-reach/archive/main.zip"
AGENT_REACH_VENV = Path.home() / ".agent-reach-venv"
DEFAULT_CHANNELS = "linkedin,twitter,reddit,opencli"


class CliAgentReachClient:
    """Agent-Reach install/doctor via CLI; search/read via Exa/Jina fetch layer."""

    def __init__(self, binary: str = "agent-reach", fetch: FetchClient | None = None) -> None:
        self.binary = binary
        self._fetch = fetch

    def _get_fetch(self) -> FetchClient:
        if self._fetch is None:
            settings = get_settings()
            self._fetch = FetchClient(
                exa_api_key=settings.exa_api_key,
                jina_api_key=settings.jina_api_key,
            )
        return self._fetch

    def resolve_binary(self) -> str | None:
        """PATH first, then ~/.agent-reach-venv/bin/agent-reach."""
        found = shutil.which(self.binary)
        if found:
            return found
        venv_bin = AGENT_REACH_VENV / "bin" / self.binary
        if venv_bin.is_file() and os.access(venv_bin, os.X_OK):
            return str(venv_bin)
        return None

    def _which(self) -> str | None:
        return self.resolve_binary()

    async def _run(
        self, *args: str, timeout: float = 120.0, exe: str | None = None
    ) -> tuple[int, str, str]:
        binary = exe or self._which()
        if not binary:
            return 127, "", f"{self.binary} not found on PATH or {AGENT_REACH_VENV}/bin"
        proc = await asyncio.create_subprocess_exec(
            binary,
            *args,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env={**os.environ, "PATH": f"{Path(binary).parent}:{os.environ.get('PATH', '')}"},
        )
        try:
            stdout_b, stderr_b = await asyncio.wait_for(proc.communicate(), timeout=timeout)
        except asyncio.TimeoutError:
            proc.kill()
            await proc.communicate()
            return 124, "", "timeout"
        return (
            proc.returncode or 0,
            stdout_b.decode("utf-8", errors="replace"),
            stderr_b.decode("utf-8", errors="replace"),
        )

    async def _ensure_package(self) -> dict[str, Any]:
        """Install agent-reach CLI into ~/.agent-reach-venv from GitHub (not PyPI)."""
        existing = self._which()
        if existing:
            code, out, err = await self._run("version", exe=existing, timeout=30.0)
            version = (out or err or "").strip() or "unknown"
            return {
                "ok": True,
                "already_present": True,
                "path": existing,
                "version": version,
                "message": f"agent-reach already present ({version})",
            }

        uv = shutil.which("uv")
        python = shutil.which("python3") or shutil.which("python")
        steps: list[str] = []

        if not AGENT_REACH_VENV.exists():
            if uv:
                proc = await asyncio.create_subprocess_exec(
                    uv,
                    "venv",
                    str(AGENT_REACH_VENV),
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )
                so, se = await proc.communicate()
                steps.append((so or se).decode("utf-8", errors="replace"))
                if proc.returncode != 0:
                    return {
                        "ok": False,
                        "message": f"Failed to create venv: {steps[-1]}",
                        "steps": steps,
                    }
            elif python:
                proc = await asyncio.create_subprocess_exec(
                    python,
                    "-m",
                    "venv",
                    str(AGENT_REACH_VENV),
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )
                so, se = await proc.communicate()
                steps.append((so or se).decode("utf-8", errors="replace"))
                if proc.returncode != 0:
                    return {
                        "ok": False,
                        "message": f"Failed to create venv: {steps[-1]}",
                        "steps": steps,
                    }
            else:
                return {
                    "ok": False,
                    "message": "Neither uv nor python3 found — cannot install agent-reach",
                }

        venv_python = AGENT_REACH_VENV / "bin" / "python"
        if not venv_python.is_file():
            return {"ok": False, "message": f"venv python missing at {venv_python}", "steps": steps}

        if uv:
            proc = await asyncio.create_subprocess_exec(
                uv,
                "pip",
                "install",
                "--python",
                str(venv_python),
                AGENT_REACH_GIT,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
        else:
            proc = await asyncio.create_subprocess_exec(
                str(venv_python),
                "-m",
                "pip",
                "install",
                AGENT_REACH_GIT,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
        so, se = await proc.communicate()
        steps.append((so or se).decode("utf-8", errors="replace"))
        if proc.returncode != 0:
            return {
                "ok": False,
                "message": (
                    "Failed to install agent-reach from GitHub. "
                    f"Detail: {steps[-1][-800:]}"
                ),
                "source": AGENT_REACH_GIT,
                "steps": steps,
            }

        binary = self._which()
        if not binary:
            return {
                "ok": False,
                "message": (
                    f"Package installed but binary not found under {AGENT_REACH_VENV}/bin. "
                    f"Try: {venv_python} -m pip install {AGENT_REACH_GIT}"
                ),
                "steps": steps,
            }

        code, out, err = await self._run("version", exe=binary, timeout=30.0)
        version = (out or err or "").strip() or "installed"
        return {
            "ok": True,
            "already_present": False,
            "path": binary,
            "version": version,
            "source": AGENT_REACH_GIT,
            "message": f"Installed agent-reach {version} into {AGENT_REACH_VENV}",
            "steps": steps[-1][-500:] if steps else "",
        }

    async def install(self) -> dict[str, Any]:
        """
        1) Ensure CLI package (GitHub → ~/.agent-reach-venv)
        2) Run `agent-reach install --env=auto --channels=...` for job platforms
        """
        pkg = await self._ensure_package()
        if not pkg.get("ok"):
            return pkg

        binary = pkg.get("path") or self._which()
        code, out, err = await self._run(
            "install",
            "--env=auto",
            f"--channels={DEFAULT_CHANNELS}",
            exe=binary,
            timeout=600.0,
        )
        setup_ok = code == 0
        # Soft-ok: package present even if channel setup partially failed
        return {
            "ok": setup_ok or bool(binary),
            "package": pkg,
            "path": binary,
            "version": pkg.get("version"),
            "channels": DEFAULT_CHANNELS,
            "setup_exit_code": code,
            "setup_ok": setup_ok,
            "message": (
                f"{pkg.get('message', '')}\n"
                f"Channel setup ({DEFAULT_CHANNELS}): "
                f"{'ok' if setup_ok else 'finished with warnings'}\n"
                f"{(out or err)[-1200:]}"
            ).strip(),
            "stdout": out[-2000:] if out else "",
            "stderr": err[-2000:] if err else "",
        }

    async def doctor(self) -> DoctorStatus:
        binary = self._which()
        if not binary:
            return DoctorStatus(installed=False, channels=[], raw={"error": "not installed"})

        code, out, err = await self._run("doctor", "--json", exe=binary)
        raw: dict[str, Any] = {}
        if out.strip():
            try:
                parsed = json.loads(out)
                raw = parsed if isinstance(parsed, dict) else {"result": parsed}
            except json.JSONDecodeError:
                raw = {"stdout": out, "stderr": err, "code": code}

        channels = _parse_doctor_channels(raw, out)
        return DoctorStatus(installed=True, channels=channels, raw=raw)

    async def search_native(
        self,
        platform: str,
        keywords: list[str],
        location: str,
        *,
        query_template: str | None = None,
    ) -> list[dict[str, Any]]:
        """Search LinkedIn/X/Reddit via OpenCLI (agent-reach v1.5+ has no search CLI)."""
        opencli = shutil.which("opencli")
        if not opencli:
            logger.warning("native search skipped — opencli not on PATH")
            return []

        # Cap keyword explosion (profile roles can make queries huge / rejected)
        kw_list = [k for k in keywords if k][:1] or ["software engineer"]
        kw = " ".join(kw_list)
        template = query_template or "{keywords} {location}"
        query = template.format(keywords=kw, location=location or "").strip()
        if len(query) > 80:
            query = f"hiring {kw_list[0]} {location or ''}".strip()[:80]

        args = _opencli_search_args(platform, query, location)
        if not args:
            logger.warning("native search unsupported platform: %s", platform)
            return []

        code, out, err = await self._run_opencli(*args, timeout=180.0)
        self._raise_opencli_failure("twitter" if platform == "twitter" else platform, code, out, err)

        items = _parse_search_output(out or err)
        normalized: list[dict[str, Any]] = []
        for item in items:
            mapped = _normalize_opencli_hit(item, platform)
            if mapped:
                normalized.append(mapped)
        return normalized

    async def twitter_whoami(self) -> str | None:
        """Return logged-in X username from Chrome session, or None."""
        if not shutil.which("opencli"):
            return None
        code, out, err = await self._run_opencli(
            "twitter", "whoami", "-f", "json", "--window", "background", timeout=60.0
        )
        if code != 0 and not out.strip():
            from backend.pipeline.signals_freshness import looks_rate_limited, SignalsRateLimitError

            if looks_rate_limited(f"{out}\n{err}"):
                raise SignalsRateLimitError("twitter", err[:500] or out[:500])
            logger.warning("twitter whoami failed (%s): %s", code, err[:300])
            return None
        return _parse_whoami(out or err)

    async def twitter_timeline(
        self,
        *,
        limit: int = 50,
        feed_type: str = "following",
    ) -> list[dict[str, Any]]:
        if not shutil.which("opencli"):
            logger.warning("twitter timeline skipped — opencli not on PATH")
            return []
        feed = feed_type if feed_type in {"following", "for-you"} else "following"
        args = [
            "twitter",
            "timeline",
            "--type",
            feed,
            "--limit",
            str(max(1, min(limit, 100))),
            "-f",
            "json",
            "--window",
            "background",
        ]
        code, out, err = await self._run_opencli(*args, timeout=180.0)
        self._raise_opencli_failure("twitter", code, out, err)
        items = _parse_search_output(out or err)
        normalized: list[dict[str, Any]] = []
        for item in items:
            mapped = _normalize_opencli_hit(item, "twitter")
            if mapped:
                normalized.append(mapped)
        return normalized

    async def linkedin_whoami(self) -> str | None:
        """Return logged-in LinkedIn public id / name from Chrome session."""
        if not shutil.which("opencli"):
            return None
        code, out, err = await self._run_opencli(
            "linkedin", "whoami", "-f", "json", "--window", "background", timeout=60.0
        )
        if code != 0 and not out.strip():
            from backend.pipeline.signals_freshness import SignalsRateLimitError, looks_rate_limited

            if looks_rate_limited(f"{out}\n{err}"):
                raise SignalsRateLimitError("linkedin", err[:500] or out[:500])
            logger.warning("linkedin whoami failed (%s): %s", code, err[:300])
            return None
        return _parse_whoami(out or err)

    async def linkedin_timeline(self, *, limit: int = 50) -> list[dict[str, Any]]:
        if not shutil.which("opencli"):
            logger.warning("linkedin timeline skipped — opencli not on PATH")
            return []
        args = [
            "linkedin",
            "timeline",
            "--limit",
            str(max(1, min(limit, 100))),
            "-f",
            "json",
            "--window",
            "background",
        ]
        code, out, err = await self._run_opencli(*args, timeout=180.0)
        self._raise_opencli_failure("linkedin", code, out, err)
        items = _parse_search_output(out or err)
        normalized: list[dict[str, Any]] = []
        for item in items:
            mapped = _normalize_opencli_hit(item, "linkedin")
            if mapped:
                normalized.append(mapped)
        return normalized

    def _raise_opencli_failure(self, platform: str, code: int, out: str, err: str) -> None:
        if code == 0 or out.strip():
            return
        from backend.pipeline.signals_freshness import SignalsRateLimitError, looks_rate_limited

        combined = f"{out}\n{err}"
        if looks_rate_limited(combined):
            raise SignalsRateLimitError(platform, err[:500] or out[:500])
        logger.warning("opencli %s failed (%s): %s", platform, code, err[:500])

    async def _run_opencli(
        self, *args: str, timeout: float = 120.0
    ) -> tuple[int, str, str]:
        binary = shutil.which("opencli")
        if not binary:
            return 127, "", "opencli not found on PATH"
        proc = await asyncio.create_subprocess_exec(
            binary,
            *args,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env={**os.environ},
        )
        try:
            stdout_b, stderr_b = await asyncio.wait_for(proc.communicate(), timeout=timeout)
        except asyncio.TimeoutError:
            proc.kill()
            await proc.communicate()
            return 124, "", "timeout"
        return (
            proc.returncode or 0,
            stdout_b.decode("utf-8", errors="replace"),
            stderr_b.decode("utf-8", errors="replace"),
        )

    async def search(
        self,
        platform: str,
        keywords: list[str],
        location: str,
        *,
        include_domains: list[str] | None = None,
        query_template: str | None = None,
    ) -> list[dict[str, Any]]:
        if platform in KEYCHAIN_PLATFORMS:
            return await self.search_native(
                platform,
                keywords,
                location,
                query_template=query_template,
            )
        return await self._get_fetch().search(
            platform,
            keywords,
            location,
            include_domains=include_domains,
            query_template=query_template,
        )

    async def read(self, url: str) -> str:
        return await self._get_fetch().read(url)


def _parse_doctor_channels(raw: dict[str, Any], stdout: str) -> list[DoctorChannelStatus]:
    channels: list[DoctorChannelStatus] = []
    candidates = raw.get("channels") or raw.get("platforms") or raw.get("backends")
    # Agent-Reach v1.5+ doctor --json is a top-level map of channel → {status, ...}
    if candidates is None and raw:
        sample = next((v for v in raw.values() if isinstance(v, dict)), None)
        if isinstance(sample, dict) and "status" in sample:
            candidates = raw

    if isinstance(candidates, dict):
        for name, info in candidates.items():
            if not isinstance(info, dict):
                channels.append(DoctorChannelStatus(name=str(name).lower(), healthy=bool(info)))
                continue
            status = str(info.get("status") or "").lower()
            healthy = status in {"ok", "ready", "healthy"} or bool(
                info.get("ok") or info.get("healthy")
            )
            detail = str(
                info.get("message")
                or info.get("detail")
                or info.get("active_backend")
                or status
            )
            channels.append(
                DoctorChannelStatus(name=str(name).lower(), healthy=healthy, detail=detail[:240])
            )
        return channels
    if isinstance(candidates, list):
        for item in candidates:
            if isinstance(item, dict):
                name = str(item.get("name") or item.get("channel") or "unknown").lower()
                status = str(item.get("status") or "").lower()
                healthy = status in {"ok", "ready"} or bool(
                    item.get("ok") or item.get("healthy")
                )
                channels.append(
                    DoctorChannelStatus(
                        name=name,
                        healthy=healthy,
                        detail=str(item.get("detail") or item.get("message") or "")[:240],
                    )
                )
        return channels

    text = stdout.lower()
    for name in ("linkedin", "twitter", "reddit", "web", "github", "youtube", "opencli"):
        if name in text:
            unhealthy = any(
                f"{name}" in line and ("fail" in line or "✗" in line or "error" in line or "off" in line)
                for line in text.splitlines()
            )
            channels.append(DoctorChannelStatus(name=name, healthy=not unhealthy))
    if not channels:
        channels.append(DoctorChannelStatus(name="web", healthy=True, detail="assumed"))
    return channels


def _parse_whoami(out: str) -> str | None:
    text = (out or "").strip()
    if not text:
        return None
    try:
        data = json.loads(text)
        if isinstance(data, dict):
            for key in ("username", "screen_name", "handle", "user", "name", "public_id", "plain_id"):
                val = data.get(key)
                if val and str(val).strip() and str(val).lower() not in {"true", "false"}:
                    return str(val).lstrip("@").strip()
            user = data.get("user")
            if isinstance(user, dict):
                for key in ("username", "screen_name", "handle", "public_id", "name"):
                    if user.get(key):
                        return str(user[key]).lstrip("@")
            # LinkedIn whoami: logged_in + public_id
            if data.get("logged_in") and data.get("public_id"):
                return str(data["public_id"]).lstrip("@")
        if isinstance(data, str) and data.strip():
            return data.strip().lstrip("@")
    except json.JSONDecodeError:
        pass
    # plain: "@handle" or "Logged in as handle"
    m = re.search(r"@([A-Za-z0-9_]{1,15})", text)
    if m:
        return m.group(1)
    line = text.splitlines()[0].strip()
    if line and " " not in line:
        return line.lstrip("@")
    return None


def _opencli_search_args(platform: str, query: str, location: str) -> list[str] | None:
    common = ["-f", "json", "--window", "background"]
    if platform == "twitter":
        return ["twitter", "search", query, "--limit", "15", "--product", "live", *common]
    if platform == "reddit":
        return ["reddit", "search", query, "--limit", "15", *common]
    if platform == "linkedin":
        args = ["linkedin", "search", query, "--limit", "15", *common]
        if location:
            args.extend(["--location", location])
        return args
    return None


def _normalize_opencli_hit(item: dict[str, Any], platform: str) -> dict[str, Any] | None:
    from backend.pipeline.signals_freshness import parse_posted_at

    url = str(
        item.get("url")
        or item.get("link")
        or item.get("source_url")
        or item.get("job_url")
        or ""
    ).strip()
    if not url and platform == "twitter" and item.get("id"):
        url = f"https://x.com/i/status/{item['id']}"
    if not url:
        return None

    if platform == "twitter":
        title = str(item.get("text") or item.get("title") or "")[:120]
        author = str(item.get("author") or "")
        snippet = str(item.get("text") or "")
        company = author
        role = title
        posted = item.get("created_at")
    elif platform == "reddit":
        title = str(item.get("title") or "")
        author = str(item.get("author") or "")
        snippet = str(item.get("selftext") or item.get("title") or "")
        company = str(item.get("subreddit") or author)
        role = title
        posted = item.get("created_utc") or item.get("created_at")
    else:  # linkedin — jobs search *or* home timeline posts
        text = str(item.get("text") or "")
        title = str(
            item.get("title")
            or item.get("role")
            or item.get("headline")
            or text[:120]
            or ""
        )[:120]
        author = str(item.get("author") or item.get("company") or "")
        company = str(item.get("company") or author)
        snippet = str(
            item.get("description")
            or item.get("snippet")
            or text
            or item.get("salary")
            or title
        )
        role = str(item.get("role") or item.get("title") or title)
        posted = item.get("listed") or item.get("posted_at") or item.get("created_at")

    parsed = parse_posted_at(posted)
    return {
        "url": url,
        "title": title,
        "company": company,
        "snippet": snippet,
        "author": author or None,
        "source_platform": platform,
        "source_url": url,
        "apply_url": url,
        "jd_raw": snippet or title,
        "role": role,
        "posted_at": parsed.isoformat() if parsed else None,
        "location": item.get("location"),
    }


def _parse_search_output(out: str) -> list[dict[str, Any]]:
    text = out.strip()
    if not text:
        return []
    try:
        data = json.loads(text)
        if isinstance(data, list):
            return [x for x in data if isinstance(x, dict)]
        if isinstance(data, dict):
            for key in ("results", "items", "data", "jobs"):
                if isinstance(data.get(key), list):
                    return [x for x in data[key] if isinstance(x, dict)]
            return [data]
    except json.JSONDecodeError:
        pass

    items: list[dict[str, Any]] = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
            if isinstance(obj, dict):
                items.append(obj)
        except json.JSONDecodeError:
            continue
    if items:
        return items

    urls = re.findall(r"https?://[^\s)\]\">]+", text)
    return [{"url": u, "title": u, "snippet": ""} for u in urls[:20]]
