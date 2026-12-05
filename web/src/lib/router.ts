import { useSyncExternalStore } from "react";

// Two pages and a booking review: the History API is enough.

export type Route =
  | { page: "queue" }
  | { page: "review"; bookingId: string }
  | { page: "log" }
  | { page: "not-found" };

export const paths = {
  queue: "/",
  review: (bookingId: string) => `/bookings/${bookingId}`,
  log: "/confirmations",
};

export function parse(pathname: string): Route {
  if (pathname === "/") return { page: "queue" };
  if (pathname === paths.log) return { page: "log" };
  const review = /^\/bookings\/(BKG-\d+)$/.exec(pathname);
  return review ? { page: "review", bookingId: review[1] } : { page: "not-found" };
}

const NAVIGATE = "app:navigate";

export function navigate(path: string) {
  if (path !== window.location.pathname) {
    window.history.pushState(null, "", path);
    window.dispatchEvent(new Event(NAVIGATE));
    window.scrollTo(0, 0);
  }
}

function subscribe(onChange: () => void) {
  window.addEventListener("popstate", onChange);
  window.addEventListener(NAVIGATE, onChange);
  return () => {
    window.removeEventListener("popstate", onChange);
    window.removeEventListener(NAVIGATE, onChange);
  };
}

export const usePathname = () => useSyncExternalStore(subscribe, () => window.location.pathname);
