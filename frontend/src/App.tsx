import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { AppShell } from "./components/layout/AppShell";
import { AdversarialLab } from "./pages/AdversarialLab";
import { AuditExplorer } from "./pages/AuditExplorer";
import { CallInspector } from "./pages/CallInspector";
import { DifferentialComparison } from "./pages/DifferentialComparison";
import { DisagreementReview } from "./pages/DisagreementReview";
import { HowItWorks } from "./pages/HowItWorks";
import { LandingPage } from "./pages/LandingPage";
import { Overview } from "./pages/Overview";
import { Performance } from "./pages/Performance";
import { RegressionLab } from "./pages/RegressionLab";
import { SystemHealth } from "./pages/SystemHealth";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      staleTime: 5000,
    },
  },
});

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route
            path="/*"
            element={
              <AppShell>
                <Routes>
                  <Route path="/dashboard" element={<Overview />} />
                  <Route path="/audits" element={<AuditExplorer />} />
                  <Route path="/calls/:callId" element={<CallInspector />} />
                  <Route path="/comparisons" element={<DifferentialComparison />} />
                  <Route path="/reviews" element={<DisagreementReview />} />
                  <Route path="/adversarial" element={<AdversarialLab />} />
                  <Route path="/regressions" element={<RegressionLab />} />
                  <Route path="/performance" element={<Performance />} />
                  <Route path="/health" element={<SystemHealth />} />
                  <Route path="/how-it-works" element={<HowItWorks />} />
                </Routes>
              </AppShell>
            }
          />
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  );
}
