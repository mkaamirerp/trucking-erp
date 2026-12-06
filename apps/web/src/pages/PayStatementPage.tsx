import { Link, useParams } from "react-router-dom";
import PayPageFrame from "@/components/pay/PayPageFrame";

/** One person's pay statement, in the approved design (docs/payroll/pay-statements-v1.html). */
export default function PayStatementPage() {
  const { runId, statementId } = useParams();
  return (
    <div className="mx-auto w-full max-w-[900px] space-y-3 px-4 py-6">
      <Link to={`/payroll/runs/${runId}`} className="text-sm text-[var(--trk-text-muted)]">&larr; Pay run</Link>
      <PayPageFrame path={`/pay-runs/${runId}/statements/${statementId}/view`} title={`Pay statement ${statementId}`} />
    </div>
  );
}
