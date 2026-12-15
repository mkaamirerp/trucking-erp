import { Link } from "react-router-dom";

/** Owner 2026-12-15: one company per email; adding another company from the owner's portal is future work.
 *  Replaces the Add workspace form (AddWorkspacePage.tsx, kept for that design); the backend refuses POST /auth/workspaces too. */
export default function AddCompanyUnavailablePage() {
  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex items-center justify-center p-4">
      <div className="w-full max-w-md rounded-2xl border border-slate-800 bg-slate-900/70 p-6 space-y-3" data-testid="add-company-unavailable">
        <h1 className="text-lg font-semibold">Adding another company is not available yet</h1>
        <p className="text-sm text-slate-300">
          Each email can have one TruckERP company. Adding another company will be offered later from your company portal.
        </p>
        <p className="text-sm text-slate-300">Sign in on your company web address to keep working in your existing company.</p>
        <Link to="/" className="inline-block rounded-lg border border-slate-700 px-3 py-2 text-sm hover:bg-slate-800">Back to home</Link>
      </div>
    </div>
  );
}
