import { Link } from "react-router-dom";
import { buttonClass } from "../components/ui/Button";
import { Kicker, PageTitle } from "../components/ui/kit";

export default function NotFoundPage() {
  return (
    <div className="mx-auto max-w-[620px] py-10">
      <Kicker>Erreur 404</Kicker>
      <PageTitle>Page introuvable</PageTitle>
      <p className="mt-4 text-[17px] leading-normal text-tx2">
        Cette adresse ne mène nulle part. La page a peut-être été déplacée, ou le lien est incomplet.
      </p>
      <div className="mt-7 flex flex-wrap gap-3">
        <Link to="/" className={buttonClass("primary")}>
          Retour à l’accueil
        </Link>
        <Link to="/play" className={buttonClass("secondary")}>
          Jouer
        </Link>
      </div>
    </div>
  );
}
