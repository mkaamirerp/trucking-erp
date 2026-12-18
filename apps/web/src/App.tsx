import { Routes, Route, Navigate, useLocation, useParams } from "react-router-dom";
import { lazy, Suspense } from "react";
import Layout from "./components/Layout";
import LandingPage from "./pages/LandingPage";
import SignupPage from "./pages/SignupPage";
import WorkspaceIntakePage from "./pages/WorkspaceIntakePage";
import AccountRecoveryPage from "./pages/AccountRecoveryPage";
import ReturningOwnerPage from "./pages/ReturningOwnerPage";
import CompanySetupPage from "./pages/CompanySetupPage";
import LoginPage from "./pages/LoginPage";
import { TenantGatedLogin } from "./components/TenantGatedLogin";
import ForgotPasswordPage from "./pages/ForgotPasswordPage";
import ResetPasswordPage from "./pages/ResetPasswordPage";
import DashboardPage from "./pages/DashboardPage";
import FleetPage from "./pages/FleetPage";
import FleetUnitPage from "./pages/FleetUnitPage";
import BrokersPage from "./pages/BrokersPage";
import BrokerDetailPage from "./pages/BrokerDetailPage";
import LoadsListPage from "./pages/LoadsListPage";
import DispatchPage from "./pages/DispatchPage";
import LoadInboxPage from "./pages/LoadInboxPage";
import LoadWorkspacePageRoute from "./pages/LoadWorkspacePage";
import TripWorkspacePage from "./pages/TripWorkspacePage";
import PayRunsPage from "./pages/PayRunsPage";
import PayChargesPage from "./pages/PayChargesPage";
import PayRunPage from "./pages/PayRunPage";
import PayStatementPage from "./pages/PayStatementPage";
import TripContainerPage from "./pages/trip-container/TripContainerPage";
import TripsListPage from "./pages/TripsListPage";
import FutureMovementPlansPage from "./pages/FutureMovementPlansPage";
import ApplicationOnboardingAdminListPage from "./pages/ApplicationOnboardingAdminListPage";
import ApplicationOnboardingAdminDetailPage from "./pages/ApplicationOnboardingAdminDetailPage";
import PeopleWorkspacePage from "./pages/PeopleWorkspacePage";
import OnboardingApplicantPage from "./pages/OnboardingApplicantPage";
import OfferPage from "./pages/OfferPage";
import PeopleDocumentUploadPage from "./pages/PeopleDocumentUploadPage";
const DlCapturePage = lazy(() => import("./pages/DlCapturePage"));
import AdminLayout from "./components/AdminLayout";
import AdminCompanyProfilePage from "./pages/AdminCompanyProfilePage";
import AccessPoliciesPage from "./pages/AccessPoliciesPage";
import AdminPlaceholderPage from "./pages/AdminPlaceholderPage";
import AcceptInvitePage from "./pages/AcceptInvitePage";
import AddCompanyUnavailablePage from "./pages/AddCompanyUnavailablePage";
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
import CompanyEmailSettingsPage from "./pages/CompanyEmailSettingsPage";
import WhatsAppTestPage from "./pages/WhatsAppTestPage";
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
import PlatformCataloguePage from "./pages/PlatformCataloguePage";
import PlatformBillingPage from "./pages/PlatformBillingPage";
import PlatformBillingAccountPage from "./pages/PlatformBillingAccountPage";
import PlatformRecordPaymentPage from "./pages/PlatformRecordPaymentPage";
import PlatformBillingSettingsPage from "./pages/PlatformBillingSettingsPage";
import PlatformInvoicePage from "./pages/PlatformInvoicePage";
import PlatformSellerPage from "./pages/PlatformSellerPage";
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
    /^\/company-setup/.test(location.pathname) ||
    /^\/account-setup/.test(location.pathname) ||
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
    /^\/account-recovery/.test(location.pathname) ||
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

  // Suspended / closed company: the owner may sign in but only sees the recovery page (the backend refuses every other request anyway).
  const restrictedMode = me?.access_mode === "suspended" || me?.access_mode === "closed";
  if (isAppRoute && authReady && isValid && !loading && !error && restrictedMode && !location.pathname.startsWith("/account-recovery")) {
    return <Navigate to="/account-recovery" replace />;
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
      <Route path="/returning-owner" element={<ReturningOwnerPage />} />
      <Route path="/create-workspace" element={<SignupPage publicWorkspaceEntry />} />
      <Route path="/add-workspace" element={<AddCompanyUnavailablePage />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="/reset-password" element={<ResetPasswordPage />} />
      <Route path="/accept-invite" element={<AcceptInvitePage />} />
      <Route path="/onboarding" element={<OnboardingApplicantPage />} />
      <Route path="/offer" element={<OfferPage />} />
      <Route path="/people-document-upload" element={<PeopleDocumentUploadPage />} />
      <Route
        path="/dl-capture/:token"
        element={
          <Suspense fallback={<div className="min-h-screen bg-gray-900 p-6 text-gray-200">Loading…</div>}>
            <DlCapturePage />
          </Suspense>
        }
      />
      <Route path="/account-recovery" element={<AccountRecoveryPage />} />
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
            <DispatchPage />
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
      <Route path="/fleet/trucks/new" element={<Layout><FleetUnitPage kind="truck" isNew /></Layout>} />
      <Route path="/fleet/trailers/new" element={<Layout><FleetUnitPage kind="trailer" isNew /></Layout>} />
      <Route path="/fleet/trucks/:id" element={<Layout><FleetUnitPage kind="truck" /></Layout>} />
      <Route path="/fleet/trailers/:id" element={<Layout><FleetUnitPage kind="trailer" /></Layout>} />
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
        path="/payroll"
        element={
          <AdminRouteGuard>
            <Layout>
              <PayRunsPage />
            </Layout>
          </AdminRouteGuard>
        }
      />
      <Route
        path="/payroll/charges"
        element={
          <AdminRouteGuard>
            <Layout>
              <PayChargesPage />
            </Layout>
          </AdminRouteGuard>
        }
      />
      <Route
        path="/payroll/runs/:runId"
        element={
          <AdminRouteGuard>
            <Layout>
              <PayRunPage />
            </Layout>
          </AdminRouteGuard>
        }
      />
      <Route
        path="/payroll/runs/:runId/statements/:statementId"
        element={
          <AdminRouteGuard>
            <Layout>
              <PayStatementPage />
            </Layout>
          </AdminRouteGuard>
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
        <Route path="roles" element={<AccessPoliciesPage />} />
        <Route path="dispatch-numbering" element={<AdminDispatchNumberingPage />} />
        <Route path="broker-intake" element={<AdminBrokerIntakePage />} />
        <Route path="settings/email" element={<AdminEmailConfigPage />} />
        <Route path="settings/company-email" element={<CompanyEmailSettingsPage />} />
        <Route path="settings/whatsapp" element={<WhatsAppTestPage />} />
        <Route path="integrations/smtp" element={<Navigate to="/admin/settings/email" replace />} />
        <Route path="integrations/eld" element={<AdminIntegrationsPage />} />
        <Route path="integrations/fuel" element={<Navigate to={OPS.FUEL_PROVIDERS} replace />} />
        <Route path="onboarding" element={<AdminPlaceholderPage title="Onboarding Settings" description="Onboarding workflow and invite defaults." />} />
        <Route path="documents" element={<AdminPlaceholderPage title="Document Rules" description="Required documents and expiry rules." />} />
      </Route>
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
        <Route path="billing" element={<PlatformBillingPage />} />
        <Route path="billing/accounts/:tenantId" element={<PlatformBillingAccountPage />} />
        <Route path="billing/payments/new" element={<PlatformRecordPaymentPage />} />
        <Route path="billing/settings" element={<PlatformBillingSettingsPage />} />
        <Route path="billing/invoices/:invoiceId" element={<PlatformInvoicePage />} />
        <Route path="billing/seller" element={<PlatformSellerPage />} />
        <Route path="prices" element={<PlatformCataloguePage />} />
        <Route path="billing/catalogue" element={<Navigate to="/platform/prices" replace />} />
        <Route path="global-booking-brokers" element={<PlatformGlobalBookingBrokersPage />} />
        <Route path="login-failures" element={<PlatformLoginFailuresPage />} />
        <Route path="testing/unlock-login" element={<PlatformUnlockLoginPage />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default App;
