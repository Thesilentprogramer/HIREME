export const FILTER_PLATFORMS: { id: string; label: string }[] = [
  { id: "linkedin", label: "LinkedIn" },
  { id: "twitter", label: "X / Twitter" },
  { id: "reddit", label: "Reddit" },
  { id: "wellfound", label: "Wellfound" },
  { id: "indeed", label: "Indeed" },
  { id: "workatstartup", label: "Work at a Startup" },
  { id: "instahyre", label: "Instahyre" },
  { id: "job24x", label: "Job24x" },
  { id: "jobfound", label: "Jobfound" },
  { id: "manual", label: "Manual entry" },
  { id: "url", label: "Pasted URL" },
];

export const WEB_PLATFORM_OPTIONS: { id: string; label: string }[] = [
  { id: "wellfound", label: "Wellfound" },
  { id: "workatstartup", label: "Work at a Startup" },
  { id: "indeed", label: "Indeed" },
  { id: "instahyre", label: "Instahyre" },
  { id: "job24x", label: "Job24x" },
  { id: "jobfound", label: "Jobfound" },
];

export const NATIVE_PLATFORM_OPTIONS: { id: string; label: string }[] = [
  { id: "linkedin", label: "LinkedIn" },
  { id: "twitter", label: "X / Twitter" },
  { id: "reddit", label: "Reddit" },
];

export function platformLabel(id: string): string {
  return FILTER_PLATFORMS.find((p) => p.id === id)?.label ?? id;
}
