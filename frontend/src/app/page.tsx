import { ApiStatus } from "@/components/api-status";

export default function Home() {
  return (
    <main className="min-h-screen px-6 py-8 sm:px-10 lg:px-16">
      <div className="mx-auto flex min-h-[calc(100vh-4rem)] max-w-6xl flex-col">
        <header className="flex items-center justify-between border-b border-white/10 pb-6">
          <div className="flex items-center gap-3">
            <span className="logo-mark">G</span>
            <span className="font-semibold tracking-tight">GameScope</span>
          </div>
          <ApiStatus />
        </header>

        <section className="flex flex-1 flex-col justify-center py-20">
          <div className="max-w-3xl">
            <span className="eyebrow">Platform Foundation</span>
            <h1 className="mt-7 text-5xl font-semibold leading-[1.05] tracking-[-0.045em] sm:text-7xl">
              GameScope Intelligence Platform
            </h1>
            <p className="mt-7 max-w-2xl text-lg leading-8 text-slate-400 sm:text-xl">
              Game data, trends, prices and intelligence in one platform.
            </p>
          </div>

          <div className="empty-state mt-16">
            <div className="empty-icon" aria-hidden="true">◇</div>
            <div>
              <h2 className="text-lg font-medium text-slate-100">The foundation is ready</h2>
              <p className="mt-2 max-w-xl leading-7 text-slate-400">
                No game data is available yet. Data sources and intelligence modules will arrive in the next development phase.
              </p>
            </div>
          </div>
        </section>

        <footer className="border-t border-white/10 py-6 text-sm text-slate-500">
          GameScope · Foundation release 0.1.0
        </footer>
      </div>
    </main>
  );
}

