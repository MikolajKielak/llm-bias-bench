"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

/** The main menu; the current page is marked for sighted users and screen readers. */
export function Nav({ links }: { links: { href: string; label: string }[] }) {
  const here = usePathname();
  const same = (href: string) => here.replace(/\/$/, "") === href.replace(/\/$/, "");
  return (
    <nav aria-label="Main" className="mx-auto flex max-w-5xl flex-wrap gap-x-5 gap-y-1 px-4 py-3 text-sm">
      {links.map(({ href, label }) => (
        <Link
          key={href}
          href={href}
          aria-current={same(href) ? "page" : undefined}
          className="aria-[current=page]:font-semibold aria-[current=page]:text-ink aria-[current=page]:no-underline"
        >
          {label}
        </Link>
      ))}
    </nav>
  );
}
