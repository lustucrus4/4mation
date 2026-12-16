import { NavLink, Navigate, Route, Routes } from "react-router-dom";
import { tabClass } from "../../components/ui/kit";
import { useAccount } from "../../hooks/useAccount";
import NotFoundPage from "../NotFoundPage";
import BrainTrainingPage from "./BrainTrainingPage";
import SolverPage from "./SolverPage";

/**
 * Pages de développement, réservées aux comptes administrateurs. Pour tout autre visiteur,
 * ces adresses se comportent comme une page qui n'existe pas (et l'API refuse les données).
 */
export default function AdminLayout() {
  const { isAdmin, authLoading, loading, authenticated } = useAccount();

  if (authLoading || (authenticated && loading)) {
    return <p className="text-mut">Chargement…</p>;
  }
  if (!isAdmin) return <NotFoundPage />;

  return (
    <div>
      <nav aria-label="Pages de développement" className="mb-6 flex gap-7 border-b border-line">
        <NavLink to="/admin/cerveau" className={tabClass}>
          Cerveau
        </NavLink>
        <NavLink to="/admin/solveur" className={tabClass}>
          Solveur
        </NavLink>
      </nav>
      <Routes>
        <Route index element={<Navigate to="cerveau" replace />} />
        <Route path="cerveau" element={<BrainTrainingPage />} />
        <Route path="solveur" element={<SolverPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Routes>
    </div>
  );
}
