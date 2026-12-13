import { Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import { LiveContext, useLiveStream } from "./services/hooks";
import Alerts from "./pages/Alerts";
import Analytics from "./pages/Analytics";
import LogExplorer from "./pages/LogExplorer";
import Overview from "./pages/Overview";
import Services from "./pages/Services";
import Settings from "./pages/Settings";

export default function App() {
  const live = useLiveStream(200); // one WebSocket shared by every page
  return (
    <LiveContext.Provider value={live}>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<Overview />} />
          <Route path="logs" element={<LogExplorer />} />
          <Route path="services" element={<Services />} />
          <Route path="alerts" element={<Alerts />} />
          <Route path="analytics" element={<Analytics />} />
          <Route path="settings" element={<Settings />} />
          <Route path="*" element={<div className="text-mist-500">Page not found.</div>} />
        </Route>
      </Routes>
    </LiveContext.Provider>
  );
}
