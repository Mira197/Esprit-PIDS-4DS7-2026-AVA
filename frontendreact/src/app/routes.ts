import { createBrowserRouter } from "react-router";
import { Layout } from "./components/Layout";
import { Dashboard } from "./pages/Dashboard";
import { TrainingMode } from "./pages/TrainingMode";
import { CommercialMode } from "./pages/CommercialMode";
import { MarketingIntelligence } from "./pages//bo4/MarketingIntelligence";
import { VisitIntelligence } from "./pages/VisitIntelligence";
import LiveVisitSimulation from "./pages/bo2/LiveVisitSimulation";
import IntelligentCalendar from "./pages/bo2/IntelligentCalendar";
import { BO5 } from "./pages/BO5";
import { Analytics } from "./pages/Analytics";
import { CRMIntegration } from "./pages/CRMIntegration";
import { Reports } from "./pages/Reports";
import { KnowledgeBase } from "./pages/KnowledgeBase";
import { Settings } from "./pages/Settings";
import { AdminPanel } from "./pages/AdminPanel";
import { SimulationConfig } from "./pages/bo3/SimulationConfig";
import { LiveSimulation } from "./pages/bo3/LiveSimulation";
import { PerformanceReport } from "./pages/PerformanceReport";
import { SimulationConfig } from "./pages/SimulationConfig";
import { LiveSimulation } from "./pages/LiveSimulation";
import { PerformanceReport } from "./pages/PerformanceReport";
import { BO1SimulationConfig } from "./pages/bo1/BO1SimulationConfig";
import { BO1LiveSimulation } from "./pages/bo1/BO1LiveSimulation";
import { BO1PerformanceReport } from "./pages/bo1/BO1PerformanceReport";
import { BO1TrainingMode } from "./pages/bo1/BO1TrainingMode";
import { BO1Analytics } from "./pages/bo1/BO1Analytics";

export const router = createBrowserRouter([
  {
    path: "/",
    Component: Layout,
    children: [
      { index: true, Component: Dashboard },
      { path: "training", Component: TrainingMode },
      { path: "commercial", Component: CommercialMode },
      { path: "marketing", Component: MarketingIntelligence },
      { path: "visit-intelligence", Component: VisitIntelligence },
      { path: "live-visit-simulation", Component: LiveVisitSimulation },
      { path: "intelligent-calendar", Component: IntelligentCalendar },
      { path: "bo5", Component: BO5 },
      { path: "analytics", Component: Analytics },
      { path: "crm", Component: CRMIntegration },
      { path: "reports", Component: Reports },
      { path: "knowledge-base", Component: KnowledgeBase },
      { path: "settings", Component: Settings },
      { path: "admin", Component: AdminPanel },
      { path: "simulation-config", Component: SimulationConfig },
      { path: "live-simulation", Component: LiveSimulation },
      { path: "performance-report", Component: PerformanceReport },
    ],
  },
      { path: "performance-report", Component: PerformanceReport },

      { path: "bo1/training", Component: BO1TrainingMode },
      { path: "bo1/simulation-config", Component: BO1SimulationConfig },
      { path: "bo1/performance-report", Component: BO1PerformanceReport },
      { path: "bo1/analytics", Component: BO1Analytics },
    ],
  },
  {
    path: "/live-simulation",
    Component: LiveSimulation,
  },
  {
    path: "/bo1/live-simulation",
    Component: BO1LiveSimulation,
  },
]);