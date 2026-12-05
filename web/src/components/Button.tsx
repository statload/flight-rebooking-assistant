import type { ButtonHTMLAttributes } from "react";
import styles from "./Button.module.css";

interface Props extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "primary" | "secondary";
  size?: "medium" | "small";
  block?: boolean;
}

export function Button({ variant = "primary", size = "medium", block, className, type = "button", ...rest }: Props) {
  const classes = [styles.button, styles[variant], styles[size], block && styles.block, className].filter(Boolean).join(" ");
  return <button type={type} className={classes} {...rest} />;
}
