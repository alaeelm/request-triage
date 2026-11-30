import { Route, Routes } from "react-router-dom";
import Layout from "./components/Layout.jsx";
import RunsPage from "./pages/RunsPage.jsx";
import Dashboard from "./pages/Dashboard.jsx";
import RecordPage from "./pages/RecordPage.jsx";
import ReportPage from "./pages/ReportPage.jsx";

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<RunsPage />} />
        <Route path="runs/:id" element={<Dashboard />} />
        <Route path="runs/:id/report" element={<ReportPage />} />
        <Route path="records/:id" element={<RecordPage />} />
        <Route path="*" element={<div className="empty">Page not found.</div>} />
      </Route>
    </Routes>
  );
}
