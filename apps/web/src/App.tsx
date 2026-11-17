import { Routes, Route, Navigate, useLocation, useParams } from "react-router-dom";
import { lazy, Suspense } from "react";
import Layout from "./components/Layout";
import PayPeriodsPage from "./pages/PayPeriodsPage";
import PayRunsPage from "./pages/PayRunsPage";
import PayRunNewPage from "./pages/PayRunNewPage";
import PayRunDetailPage from "./pages/PayRunDetailPage";
import DocumentsPage from "./pages/DocumentsPage";
import LandingPage from "./pages/LandingPage";
import SignupPage from "./pages/SignupPage";
import WorkspaceIntakePage from "./pages/WorkspaceIntakePage";
import CompanySetupPage from "./pages/CompanySetupPage";
import LoginPage from "./pages/LoginPage";
import { TenantGatedLogin } from "./components/TenantGatedLogin";
import ForgotPasswordPage from "./pages/ForgotPasswordPage";
import ResetPasswordPage from "./pages/ResetPasswordPage";
import DashboardPage from "./pages/DashboardPage";
import FleetPage from "./pages/FleetPage";
import BrokersPage from "./pages/BrokersPage";
import BrokerDetailPage from "./pages/BrokerDetailPage";
import LoadsListPage from "./pages/LoadsListPage";
import DeprecatedDispatchPage from "./pages/DeprecatedDispatchPage";
import LoadInboxPage from "./pages/LoadInboxPage";
import LoadWorkspacePageRoute from "./pages/LoadWorkspacePage";
import TripWorkspacePage from "./pages/TripWorkspacePage";
import TripContainerPage from "./pages/trip-container/TripContainerPage";
import TripsListPage from "./pages/TripsListPage";
import FutureMovementPlansPage from "./pages/FutureMovementPlansPage";
import LoadLabPage from "./pages/LoadLabPage";
import ApplicationOnboardingAdminListPage from "./pages/ApplicationOnboardingAdminListPage";
import ApplicationOnboardingAdminDetailPage from "./pages/ApplicationOnboardingAdminDetailPage";
import PeopleWorkspacePage from "./pages/PeopleWorkspacePage";
import OnboardingApplicantPage from "./pages/OnboardingApplicantPage";
import PeopleDocumentUploadPage from "./pages/PeopleDocumentUploadPage";
const DlCapturePage = lazy(() => import("./pages/DlCapturePage"));
import ToolsDiagnosticsPage from "./pages/ToolsDiagnosticsPage";
import AdminLayout from "./components/AdminLayout";
import AdminCompanyProfilePage from "./pages/AdminCompanyProfilePage";
import { AdminUserHubRedirect, AdminUsersListRedirect } from "./pages/AdminUsersLegacyRedirect";
import AccessPoliciesPage from "./pages/AccessPoliciesPage";
import AdminPlaceholderPage from "./pages/AdminPlaceholderPage";
import AcceptInvitePage from "./pages/AcceptInvitePage";
import AddWorkspacePage from "./pages/AddWorkspacePage";
import AdminIntegrationsPage from "./pages/AdminIntegrationsPage";
import FuelProviderConnectionsPage from "./pages/FuelProviderConnectionsPage";
import FuelReviewQueuePage from "./pages/FuelReviewQueuePage";
import FuelReviewWorkspacePage from "./pages/FuelReviewWorkspacePage";
import FuelBvdExtractionReviewPage from "./pages/FuelBvdExtractionReviewPage";
import FuelBvdHistoryPage from "./pages/FuelBvdHistoryPage";
import FuelBvdFullDetailPage from "./pages/FuelBvdFullDetailPage";
import FuelMainPage from "./pages/FuelMainPage";
import TollsManualEntryPage from "./pages/TollsManualEntryPage";
import TollsPdfReviewsPage from "./pages/TollsPdfReviewsPage";
import AdminEmailConfigPage from "./pages/AdminEmailConfigPage";
import AdminDispatchNumberingPage from "./pages/AdminDispatchNumberingPage";
import AdminBrokerIntakePage from "./pages/AdminBrokerIntakePage";
import AdminRouteGuard from "./components/AdminRouteGuard";
import UserProfilePage from "./pages/UserProfilePage";
import { useAuth } from "./contexts/AuthContext";
import { useMe } from "./hooks/useMe";
import { getTenantSlugFromHost } from "./tenant";
import { OPS, USER } from "./routes";
import PlatformApexGate from "./components/PlatformApexGate";
import PlatformShellLayout from "./components/PlatformShellLayout";
import PlatformHomePage from "./pages/PlatformHomePage";
import PlatformTenantsPage from "./pages/PlatformTenantsPage";
import PlatformTenantDetailPage from "./pages/PlatformTenantDetailPage";
import PlatformLoginFailuresPage from "./pages/PlatformLoginFailuresPage";
import PlatformUnlockLoginPage from "./pages/PlatformUnlockLoginPage";
import PlatformGlobalBookingBrokersPage from "./pages/PlatformGlobalBookingBrokersPage";

function RedirectApplicationOnboardingDetail() {
  const { id } = useParams<{ id: string }>();
  return <Navigate to={`/operations/application-onboarding-review/${id ?? ""}`} replace />;
}

function App() {
  const { authReady, isValid } = useAuth();
  const { me, loading, error } = useMe();
  const location = useLocation();

  const isAppRoute =
    /^\/payroll\//.test(location.pathname) ||
    /^\/dashboard/.test(location.pathname) ||
    /^\/dispatch/.test(location.pathname) ||
    /^\/intake/.test(location.pathname) ||
    /^\/inbox/.test(location.pathname) ||
    /^\/fleet/.test(location.pathname) ||
    /^\/brokers/.test(location.pathname) ||
    /^\/loads/.test(location.pathname) ||
    /^\/trips/.test(location.pathname) ||
    /^\/operations/.test(location.pathname) ||
    /^\/admin/.test(location.pathname) ||
    /^\/fuel/.test(location.pathname) ||
    /^\/tolls/.test(location.pathname) ||
    /^\/profile/.test(location.pathname);
  const accountSetupPath = "/account-setup";
  const onAccountSetupRoute =
    location.pathname.startsWith(accountSetupPath) || location.pathname.startsWith("/company-setup");
  const hostSlug = getTenantSlugFromHost();

  // If user hits subdomain root, send them to the right place
  if (hostSlug && location.pathname === "/") {
    const target = me?.requires_account_setup ? "/company-setup" : "/dashboard";
    return <Navigate to={target} replace />;
  }

  // Setup pages require a tenant (subdomain). On main domain, send to landing/signup.
  const onSetupRoute =
    location.pathname.startsWith("/company-setup") || location.pathname.startsWith("/account-setup");
  if (!hostSlug && onSetupRoute) {
    return <Navigate to="/" replace />;
  }

  // Wait for auth bootstrap before making auth decisions
  if (isAppRoute && !authReady) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[var(--trk-bg)] text-sm text-[var(--trk-text-muted)]">
        Loading session...
      </div>
    );
  }

  // Not authenticated -> redirect to login
  if (isAppRoute && authReady && !isValid) {
    return <Navigate to="/login" replace />;
  }

  // Authenticated; wait for /me to check requires_account_setup
  if (isAppRoute && authReady && isValid && loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[var(--trk-bg)] text-sm text-[var(--trk-text-muted)]">
        Loading session...
      </div>
    );
  }

  if (isAppRoute && authReady && isValid && error) {
    return <Navigate to="/login" replace state={{ sessionError: error }} />;
  }

  if (isAppRoute && authReady && isValid && !loading && !error && me?.requires_account_setup && !onAccountSetupRoute) {
    return <Navigate to={accountSetupPath} replace />;
  }

  return (
    <Routes>
      <Route path="/" element={<LandingPage />} />
      <Route path="/signup" element={<Navigate to="/workspace-intake" replace />} />
      <Route path="/signup/*" element={<Navigate to="/workspace-intake" replace />} />
      <Route path="/login" element={<TenantGatedLogin />} />
      <Route path="/workspace-intake" element={<WorkspaceIntakePage />} />
      <Route path="/create-workspace" element={<SignupPage publicWorkspaceEntry />} />
      <Route path="/add-workspace" element={<AddWorkspacePage />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="/reset-password" element={<ResetPasswordPage />} />
      <Route path="/accept-invite" element={<AcceptInvitePage />} />
      <Route path="/onboarding" element={<OnboardingApplicantPage />} />
      <Route path="/people-document-upload" element={<PeopleDocumentUploadPage />} />
      <Route
        path="/dl-capture/:token"
        element={
          <Suspense fallback={<div className="min-h-screen bg-gray-900 p-6 text-gray-200">Loading…</div>}>
            <DlCapturePage />
          </Suspense>
        }
      />
      <Route path="/company-setup" element={<CompanySetupPage />} />
      <Route path="/account-setup" element={<CompanySetupPage />} />
      <Route
        path={USER.PROFILE}
        element={
          <Layout>
            <UserProfilePage />
          </Layout>
        }
      />
      <Route
        path="/dashboard"
        element={
          <Layout>
            <DashboardPage />
          </Layout>
        }
      />
      <Route
        path="/dispatch"
        element={
          <Layout>
            <DeprecatedDispatchPage />
          </Layout>
        }
      />
      <Route
        path="/inbox"
        element={
          <Layout>
            <LoadInboxPage />
          </Layout>
        }
      />
      <Route
        path="/intake"
        element={
          <Layout>
            <LoadInboxPage />
          </Layout>
        }
      />
      <Route
        path="/fleet"
        element={
          <Layout>
            <FleetPage />
          </Layout>
        }
      />
      <Route
        path="/brokers"
        element={
          <Layout>
            <BrokersPage />
          </Layout>
        }
      />
      <Route
        path="/brokers/:id"
        element={
          <Layout>
            <BrokerDetailPage />
          </Layout>
        }
      />
      <Route
        path="/loads"
        element={
          <Layout>
            <LoadsListPage />
          </Layout>
        }
      />
      <Route
        path="/loads/lab"
        element={
          <Layout>
            <LoadLabPage />
          </Layout>
        }
      />
      <Route path="/loads/new" element={<LoadWorkspacePageRoute />} />
      <Route path="/loads/draft/:draftId" element={<LoadWorkspacePageRoute />} />
      <Route path="/loads/:id" element={<LoadWorkspacePageRoute />} />
      <Route
        path="/trips"
        element={
          <Layout>
            <TripsListPage />
          </Layout>
        }
      />
      <Route
        path="/trips/container"
        element={
          <Layout>
            <TripContainerPage />
          </Layout>
        }
      />
      <Route
        path="/trips/:id"
        element={
          <Layout>
            <TripWorkspacePage />
          </Layout>
        }
      />
      <Route
        path="/dispatch/future-plans"
        element={
          <Layout>
            <FutureMovementPlansPage />
          </Layout>
        }
      />
      <Route
        path="/dispatch/future-plans/:planId"
        element={
          <Layout>
            <FutureMovementPlansPage />
          </Layout>
        }
      />
      <Route
        path="/payroll/pay-periods"
        element={
          <Layout>
            <PayPeriodsPage />
          </Layout>
        }
      />
      <Route
        path="/payroll/pay-runs"
        element={
          <Layout>
            <PayRunsPage />
          </Layout>
        }
      />
      <Route
        path="/payroll/pay-runs/new"
        element={
          <Layout>
            <PayRunNewPage />
          </Layout>
        }
      />
      <Route
        path="/payroll/pay-runs/:id"
        element={
          <Layout>
            <PayRunDetailPage />
          </Layout>
        }
      />
      <Route
        path="/payroll/documents"
        element={
          <Layout>
            <DocumentsPage />
          </Layout>
        }
      />
      <Route path="/admin/users" element={<AdminUsersListRedirect />} />
      <Route path="/admin/users/:userId" element={<AdminUserHubRedirect />} />
      <Route path="/operations/people/*" element={<Layout><PeopleWorkspacePage /></Layout>} />
      <Route path="/operations/application-onboarding-review" element={<Layout><ApplicationOnboardingAdminListPage /></Layout>} />
      <Route path="/operations/application-onboarding-review/:id" element={<Layout><ApplicationOnboardingAdminDetailPage /></Layout>} />
      <Route
        path="/fuel"
        element={
          <Layout>
            <FuelMainPage />
          </Layout>
        }
      />
      <Route
        path="/tolls"
        element={
          <AdminRouteGuard>
            <Layout>
              <TollsPdfReviewsPage />
            </Layout>
          </AdminRouteGuard>
        }
      />
      <Route
        path="/tolls/pdf-reviews"
        element={
          <AdminRouteGuard>
            <Layout>
              <TollsPdfReviewsPage />
            </Layout>
          </AdminRouteGuard>
        }
      />
      <Route
        path="/tolls/manual-entry"
        element={
          <AdminRouteGuard>
            <Layout>
              <TollsManualEntryPage />
            </Layout>
          </AdminRouteGuard>
        }
      />
      <Route
        path="/fuel/providers"
        element={
          <AdminRouteGuard>
            <Layout>
              <FuelProviderConnectionsPage entryPoint="fuel" />
            </Layout>
          </AdminRouteGuard>
        }
      />
      <Route
        path="/fuel/review"
        element={
          <AdminRouteGuard>
            <Layout>
              <FuelReviewQueuePage />
            </Layout>
          </AdminRouteGuard>
        }
      />
      <Route
        path="/fuel/review/:batchId"
        element={
          <AdminRouteGuard>
            <Layout>
              <FuelReviewWorkspacePage />
            </Layout>
          </AdminRouteGuard>
        }
      />
      <Route path="/fuel/bvd/upload" element={<Navigate to={OPS.FUEL} replace />} />
      <Route
        path="/fuel/bvd/:importId/review"
        element={
          <Layout>
            <FuelBvdExtractionReviewPage />
          </Layout>
        }
      />
      <Route
        path="/fuel/history"
        element={
          <AdminRouteGuard>
            <Layout>
              <FuelBvdHistoryPage />
            </Layout>
          </AdminRouteGuard>
        }
      />
      <Route
        path="/fuel/bvd/:importId/detail"
        element={
          <Layout>
            <FuelBvdFullDetailPage />
          </Layout>
        }
      />
      {/* Redirect legacy /admin/driver-onboarding and the old /operations/driver-onboarding-review (bookmarks) to the current review screen */}
      <Route path="/admin/driver-onboarding" element={<Navigate to={OPS.APPLICATION_ONBOARDING_REVIEW} replace />} />
      <Route path="/admin/driver-onboarding/:id" element={<RedirectApplicationOnboardingDetail />} />
      <Route path="/operations/driver-onboarding-review" element={<Navigate to={OPS.APPLICATION_ONBOARDING_REVIEW} replace />} />
      <Route path="/operations/driver-onboarding-review/:id" element={<RedirectApplicationOnboardingDetail />} />
      {/* Tenant Admin (config) shell — company profile, users, settings. Role-gated. */}
      <Route
        path="/admin"
        element={
          <AdminRouteGuard>
            <AdminLayout />
          </AdminRouteGuard>
        }
      >
        <Route index element={<Navigate to="/admin/company-profile" replace />} />
        <Route path="company-profile" element={<AdminCompanyProfilePage />} />
        <Route path="users" element={<AdminUsersListRedirect />} />
        <Route path="users/:userId" element={<AdminUserHubRedirect />} />
        <Route path="roles" element={<AccessPoliciesPage />} />
        <Route path="payroll" element={<AdminPlaceholderPage title="Payroll Settings" description="Payroll configuration and defaults." />} />
        <Route path="dispatch-numbering" element={<AdminDispatchNumberingPage />} />
        <Route path="broker-intake" element={<AdminBrokerIntakePage />} />
        <Route path="settings/email" element={<AdminEmailConfigPage />} />
        <Route path="integrations/smtp" element={<Navigate to="/admin/settings/email" replace />} />
        <Route path="integrations/eld" element={<AdminIntegrationsPage />} />
        <Route path="integrations/fuel" element={<Navigate to={OPS.FUEL_PROVIDERS} replace />} />
        <Route path="onboarding" element={<AdminPlaceholderPage title="Onboarding Settings" description="Onboarding workflow and invite defaults." />} />
        <Route path="documents" element={<AdminPlaceholderPage title="Document Rules" description="Required documents and expiry rules." />} />
      </Route>
      <Route path="/tools/diagnostics" element={<ToolsDiagnosticsPage />} />
      <Route
        path="/platform"
        element={
          <PlatformApexGate>
            <PlatformShellLayout />
          </PlatformApexGate>
        }
      >
        <Route index element={<PlatformHomePage />} />
        <Route path="tenants" element={<PlatformTenantsPage />} />
        <Route path="tenants/:id" element={<PlatformTenantDetailPage />} />
        <Route path="global-booking-brokers" element={<PlatformGlobalBookingBrokersPage />} />
        <Route path="login-failures" element={<PlatformLoginFailuresPage />} />
        <Route path="testing/unlock-login" element={<PlatformUnlockLoginPage />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default App;
