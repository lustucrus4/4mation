import type { ButtonHTMLAttributes, ReactNode } from "react";

export type ButtonVariant = "primary" | "secondary" | "ghost";

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  children: ReactNode;
}

const base =
  "inline-flex min-h-[46px] items-center justify-center gap-2 rounded-md text-center text-base " +
  "leading-tight transition-colors duration-150 cursor-pointer select-none " +
  "disabled:cursor-not-allowed disabled:opacity-45";

const variants: Record<ButtonVariant, string> = {
  primary: "bg-tx px-[22px] py-2 font-semibold text-ground hover:bg-white",
  secondary:
    "border border-neut px-[22px] py-2 font-medium text-tx hover:border-mut hover:bg-hover",
  ghost: "px-3 py-2 font-medium text-mut hover:text-tx",
};

/** Classes d'un bouton, pour habiller aussi un lien (`<Link className={buttonClass()}>`). */
export function buttonClass(variant: ButtonVariant = "primary", extra = ""): string {
  return `${base} ${variants[variant]} ${extra}`.trim();
}

export default function Button({
  variant = "primary",
  className = "",
  type = "button",
  children,
  ...rest
}: ButtonProps) {
  return (
    <button type={type} className={buttonClass(variant, className)} {...rest}>
      {children}
    </button>
  );
}
