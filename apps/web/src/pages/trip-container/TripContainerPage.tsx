import { useLocation } from "react-router-dom";
import { isDispatchV31Enabled } from "./dispatchV31Flag";
import { TripContainerLegacyView } from "./TripContainerLegacyView";
import { TripContainerV31Shell } from "./TripContainerV31Shell";

/**
 * Trip Container route — default legacy UI preserves all execution handlers.
 * Preview v31 shell: append ?dispatch_v31=1 to the URL.
 */
export default function TripContainerPage() {
  const location = useLocation();
  if (isDispatchV31Enabled(location.search)) {
    return <TripContainerV31Shell />;
  }
  return <TripContainerLegacyView />;
}
