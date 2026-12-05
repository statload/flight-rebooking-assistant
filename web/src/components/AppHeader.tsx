import wordmark from "../assets/southwest-wordmark.svg";
import { paths, type Route } from "../lib/router";
import styles from "./AppHeader.module.css";
import { Link } from "./Link";

const TABS: { label: string; href: string; pages: Route["page"][]; className: string }[] = [
  { label: "Rebooking", href: paths.queue, pages: ["queue", "review"], className: styles.rebooking },
  { label: "Confirmation log", href: paths.log, pages: ["log"], className: styles.log },
];

// The service has no sign-in yet. The design shows the signed-in agent's initials here.
const AGENT_INITIALS = "YK";

export function AppHeader({ page }: { page: Route["page"] }) {
  return (
    <header className={styles.bar}>
      <div className={styles.header}>
        <div className={styles.brand}>
          <Link href={paths.queue} className={styles.wordmark}>
            <img src={wordmark} alt="Southwest" width="184" height="29" />
          </Link>
          <span className={styles.divider} />
          <span className={styles.workspace}>Operations</span>
        </div>
        <nav className={styles.nav} aria-label="Primary">
          {TABS.map((tab) => {
            const active = tab.pages.includes(page);
            return (
              <Link
                key={tab.href}
                href={tab.href}
                className={`${styles.tab} ${tab.className} ${active ? styles.active : ""}`}
                aria-current={active ? "page" : undefined}
              >
                <span>{tab.label}</span>
              </Link>
            );
          })}
        </nav>
        <span className={styles.avatar} aria-label="Signed-in agent">
          {AGENT_INITIALS}
        </span>
      </div>
    </header>
  );
}
