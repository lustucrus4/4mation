import { Routes, Route, NavLink } from "react-router-dom";
import PlayPage from "./PlayPage";
import OnlinePlayPage from "./OnlinePlayPage";
import { tabClass } from "../components/ui/kit";

function PlayNav() {
  return (
    <nav aria-label="Mode de jeu" className="mb-6 flex gap-7 border-b border-line">
      <NavLink to="/play" end className={tabClass}>
        Contre l’IA
      </NavLink>
      <NavLink to="/play/online" className={tabClass}>
        En ligne
      </NavLink>
    </nav>
  );
}

export default function PlayRoutes() {
  return (
    <div>
      <PlayNav />
      <Routes>
        <Route index element={<PlayPage />} />
        <Route path="online" element={<OnlinePlayPage />} />
      </Routes>
    </div>
  );
}
