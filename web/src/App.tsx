import { Route, Routes } from "react-router-dom";
import { Shell } from "@/components/Shell";
import { DashboardPage } from "@/pages/DashboardPage";
import { BriefsPage } from "@/pages/BriefsPage";
import { BriefDetailPage } from "@/pages/BriefDetailPage";
import { WatchlistsPage } from "@/pages/WatchlistsPage";
import { IdeasPage } from "@/pages/IdeasPage";
import { IntegrationsPage } from "@/pages/IntegrationsPage";

export default function App() {
  return (
    <Routes>
      <Route element={<Shell />}>
        <Route index element={<DashboardPage />} />
        <Route path="briefs" element={<BriefsPage />} />
        <Route path="briefs/:id" element={<BriefDetailPage />} />
        <Route path="watchlists" element={<WatchlistsPage />} />
        <Route path="ideas" element={<IdeasPage />} />
        <Route path="integrations" element={<IntegrationsPage />} />
      </Route>
    </Routes>
  );
}
