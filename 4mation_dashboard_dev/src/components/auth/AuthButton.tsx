import Button, { type ButtonVariant } from "../ui/Button";
import { openLab211Login } from "../../lib/lab211";

/** Bouton « Se connecter » : ouvre la fenêtre de connexion Lab211. */
export default function AuthButton({
  label = "Se connecter",
  variant = "primary",
}: {
  label?: string;
  variant?: ButtonVariant;
}) {
  return (
    <Button variant={variant} onClick={() => void openLab211Login()}>
      {label}
    </Button>
  );
}
