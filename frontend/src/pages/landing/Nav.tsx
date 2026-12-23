import * as Dialog from "@radix-ui/react-dialog";
import clsx from "clsx";
import { Menu, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { useMeQuery } from "@/app/session";
import { Logo } from "@/components/Logo";
import { LinkButton } from "@/components/ui";
import { StartDemoButton } from "@/pages/StartDemoButton";

import { GITHUB_URL, GitHubIcon } from "./primitives";

export const NAV_LINKS = [
  { href: "#product", label: "Product" },
  { href: "#how-it-works", label: "How it works" },
  { href: "#roles", label: "Roles" },
  { href: "#faq", label: "FAQ" },
] as const;

function NavCta() {
  const me = useMeQuery();
  return me.isSuccess ? (
    <LinkButton to="/app" variant="primary">
      Open workspace
    </LinkButton>
  ) : (
    <StartDemoButton size="md" withStatus={false} />
  );
}

/** Fixed top navigation. Transparent over the navy hero; solid with a hairline once the page scrolls. */
export function Nav() {
  const [scrolled, setScrolled] = useState(false);
  const [open, setOpen] = useState(false);
  const target = useRef<string | null>(null);

  useEffect(() => {
    const update = () => setScrolled(window.scrollY > 8);
    update();
    window.addEventListener("scroll", update, { passive: true });
    return () => window.removeEventListener("scroll", update);
  }, []);

  return (
    <header
      className={clsx(
        "on-dark fixed inset-x-0 top-0 z-40 border-b transition-colors duration-150",
        scrolled ? "border-white/10 bg-navy-900 shadow-[0_1px_0_rgb(15_27_45/0.08)]" : "border-transparent bg-transparent",
      )}
    >
      <div className="lp-container flex h-16 items-center justify-between gap-4">
        <a href="#top" className="-m-1 rounded p-1" aria-label="SafeSite, back to top">
          <Logo dark />
        </a>

        <nav aria-label="Main" className="hidden lg:block">
          <ul className="flex items-center gap-1">
            {NAV_LINKS.map((l) => (
              <li key={l.href}>
                <a href={l.href} className="rounded-md px-3 py-2 text-[15px] font-medium text-navy-200 transition-colors hover:text-white">
                  {l.label}
                </a>
              </li>
            ))}
          </ul>
        </nav>

        <div className="flex items-center gap-2">
          <a
            href={GITHUB_URL}
            className="hidden h-9 items-center gap-2 rounded-md px-3 text-[15px] font-medium text-navy-200 transition-colors hover:text-white lg:inline-flex"
          >
            <GitHubIcon />
            GitHub
          </a>
          <NavCta />

          <Dialog.Root open={open} onOpenChange={setOpen}>
            <Dialog.Trigger asChild>
              <button
                type="button"
                className="inline-flex size-10 items-center justify-center rounded-md text-white hover:bg-white/10 lg:hidden"
                aria-label="Open menu"
              >
                <Menu className="size-5" aria-hidden />
              </button>
            </Dialog.Trigger>
            <Dialog.Portal>
              <Dialog.Overlay className="fixed inset-0 z-50 bg-navy-950/60" />
              <Dialog.Content
                aria-describedby={undefined}
                className="on-dark fixed inset-x-0 top-0 z-50 max-h-dvh overflow-y-auto border-b border-white/10 bg-navy-900 pb-6 text-white shadow-pop"
                onCloseAutoFocus={(e) => {
                  // A section link was chosen: move to it instead of back to the menu button.
                  const id = target.current;
                  target.current = null;
                  const el = id ? document.getElementById(id) : null;
                  if (!el) return;
                  e.preventDefault();
                  history.replaceState(null, "", `#${id}`);
                  el.scrollIntoView();
                  el.focus({ preventScroll: true });
                }}
              >
                <Dialog.Title className="sr-only">Menu</Dialog.Title>
                <div className="lp-container flex h-16 items-center justify-between">
                  <Logo dark />
                  <Dialog.Close asChild>
                    <button type="button" className="inline-flex size-10 items-center justify-center rounded-md hover:bg-white/10" aria-label="Close menu">
                      <X className="size-5" aria-hidden />
                    </button>
                  </Dialog.Close>
                </div>
                <nav aria-label="Main" className="lp-container">
                  <ul className="border-t border-white/10">
                    {NAV_LINKS.map((l) => (
                      <li key={l.href} className="border-b border-white/10">
                        <a
                          href={l.href}
                          className="flex h-14 items-center text-[17px] font-medium"
                          onClick={(e) => {
                            e.preventDefault();
                            target.current = l.href.slice(1);
                            setOpen(false);
                          }}
                        >
                          {l.label}
                        </a>
                      </li>
                    ))}
                    <li className="border-b border-white/10">
                      <a href={GITHUB_URL} className="flex h-14 items-center gap-2 text-[17px] font-medium">
                        <GitHubIcon />
                        GitHub
                      </a>
                    </li>
                  </ul>
                </nav>
              </Dialog.Content>
            </Dialog.Portal>
          </Dialog.Root>
        </div>
      </div>
    </header>
  );
}
