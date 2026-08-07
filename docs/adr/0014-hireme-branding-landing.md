# ADR-0014: HireME branding and scroll-inspired landing

## Status

Accepted

## Context

Users found "Exit to home" confusing and wanted clearer navigation to the marketing site. "Job Intelligence OS" was too long for UI. Inspiration from [scroll-world](https://github.com/oso95/scroll-world) for immersive scroll narrative, without Higgsfield/video dependencies.

## Decision

- Rebrand **UI + browser title** to **HireME** with SVG wordmark (stylized H + text)
- Sidebar **logo click** → marketing landing; first nav item renamed **Dashboard**
- Remove footer "Exit to home"
- Landing: polished hero + **scroll-scrubbed SVG pipeline** (Find → Prep → Apply → Track)
- Repo/docs keep "Job Intelligence OS" until a full rebrand pass

## Consequences

- Logo vs Dashboard nav must stay visually distinct to avoid confusion
- scroll-world full video pipeline remains out of scope (no Higgsfield/ffmpeg)
