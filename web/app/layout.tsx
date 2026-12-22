import type { Metadata } from "next";
import "./globals.css";
import { Nav } from "@/components/Nav";
import { REPO } from "@/lib/data";
import { TASK_IDS, TASKS, slug } from "@/lib/tasks";

export const metadata: Metadata = {
  title: { default: "Do LLMs think like humans?", template: "%s · Do LLMs think like humans?" },
  description: "Six classic cognitive biases tested on four small open language models, next to the original human results.",
};

const links = [
  { href: "/", label: "Overview" },
  { href: "/contamination/", label: "Famous vs new problems" },
  ...TASK_IDS.map((id) => ({ href: `/tasks/${slug(id)}/`, label: TASKS[id].title })),
];

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="antialiased">
        <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:bg-surface focus:p-2">
          Skip to content
        </a>
        <header className="border-b border-line bg-surface">
          <Nav links={links} />
        </header>
        <main id="main" className="mx-auto max-w-5xl px-4 py-8">{children}</main>
        <footer className="mx-auto max-w-5xl border-t border-line px-4 py-6 text-sm text-muted">
          Mikołaj Kielak. <a href={REPO}>Code, raw data and method on GitHub</a>.
        </footer>
      </body>
    </html>
  );
}
