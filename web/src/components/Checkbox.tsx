import { CheckIcon } from "./icons";
import styles from "./Checkbox.module.css";

interface Props {
  label: string;
  checked: boolean;
  onChange: (checked: boolean) => void;
  disabled?: boolean;
}

export function Checkbox({ label, checked, onChange, disabled }: Props) {
  return (
    <label className={styles.field}>
      <input
        type="checkbox"
        className={styles.input}
        checked={checked}
        disabled={disabled}
        onChange={(event) => onChange(event.target.checked)}
      />
      <span className={styles.box}>
        <CheckIcon />
      </span>
      <span>{label}</span>
    </label>
  );
}
