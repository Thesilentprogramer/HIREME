import { LeadListPage } from "@/features/leads/LeadListPage";

export function App() {
  return (
    <div className="min-h-screen bg-stone-950 text-stone-100">
      <header className="border-b border-stone-800 px-6 py-4">
        <div className="mx-auto flex max-w-5xl items-center justify-between">
          <div>
            <h1 className="text-lg font-semibold tracking-tight">Job Intelligence OS</h1>
            <p className="text-sm text-stone-400">v0.1 — scraper pipeline</p>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-5xl px-6 py-8">
        <LeadListPage />
      </main>
    </div>
  );
}
