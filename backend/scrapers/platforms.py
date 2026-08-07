from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PlatformConfig:
    id: str
    channel: str  # native | web
    agent_reach_tool: str
    include_domains: tuple[str, ...] = ()
    query_template: str = "{keywords} {location}"


PLATFORMS: dict[str, PlatformConfig] = {
    "linkedin": PlatformConfig(
        id="linkedin",
        channel="native",
        agent_reach_tool="linkedin",
        query_template="{keywords} jobs {location}",
    ),
    "twitter": PlatformConfig(
        id="twitter",
        channel="native",
        agent_reach_tool="twitter",
        query_template="hiring {keywords} {location}",
    ),
    "reddit": PlatformConfig(
        id="reddit",
        channel="native",
        agent_reach_tool="reddit",
        query_template="{keywords} hiring {location}",
    ),
    "wellfound": PlatformConfig(
        id="wellfound",
        channel="web",
        agent_reach_tool="web",
        include_domains=("wellfound.com", "angel.co"),
        query_template="{keywords} {location} site:wellfound.com",
    ),
    "workatstartup": PlatformConfig(
        id="workatstartup",
        channel="web",
        agent_reach_tool="web",
        include_domains=("workatstartup.com",),
        query_template="{keywords} {location} site:workatstartup.com",
    ),
    "indeed": PlatformConfig(
        id="indeed",
        channel="web",
        agent_reach_tool="web",
        include_domains=("indeed.com",),
        query_template="{keywords} {location} site:indeed.com",
    ),
    "instahyre": PlatformConfig(
        id="instahyre",
        channel="web",
        agent_reach_tool="web",
        include_domains=("instahyre.com",),
        query_template="{keywords} {location} site:instahyre.com",
    ),
    "job24x": PlatformConfig(
        id="job24x",
        channel="web",
        agent_reach_tool="web",
        include_domains=("job24x.com",),
        query_template="{keywords} {location} site:job24x.com",
    ),
    "jobfound": PlatformConfig(
        id="jobfound",
        channel="web",
        agent_reach_tool="web",
        include_domains=("jobfound.com",),
        query_template="{keywords} {location} site:jobfound.com",
    ),
}

DEFAULT_PLATFORM_IDS: tuple[str, ...] = (
    # Native LinkedIn/X/Reddit need Chrome keychain auth — enable after Always Allow / login
    "wellfound",
    "workatstartup",
    "indeed",
    "instahyre",
    "job24x",
    "jobfound",
)

# Platforms that touch Chrome Safe Storage / OpenCLI cookies
KEYCHAIN_PLATFORMS: frozenset[str] = frozenset({"linkedin", "twitter", "reddit"})


def get_platform(platform_id: str) -> PlatformConfig | None:
    return PLATFORMS.get(platform_id)


def resolve_platforms(ids: list[str] | None = None) -> list[PlatformConfig]:
    selected = ids if ids is not None else list(DEFAULT_PLATFORM_IDS)
    return [PLATFORMS[i] for i in selected if i in PLATFORMS]
