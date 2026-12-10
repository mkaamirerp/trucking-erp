import { useEffect, useRef, useState } from "react";
import { FLEET_SEARCH_DELAY_MS } from "../../lib/fleetForm";
import { FORM_INPUT_CLS } from "./FormField";

/** Search box for the Fleet lists: calls onSearch with the trimmed text a moment after typing stops. */
export default function FleetSearchBox({
  onSearch,
  initialText = "",
}: {
  onSearch: (q: string) => void;
  initialText?: string;
}) {
  const [text, setText] = useState(initialText);
  const latest = useRef(onSearch);
  latest.current = onSearch;
  useEffect(() => {
    const id = setTimeout(() => latest.current(text.trim()), FLEET_SEARCH_DELAY_MS);
    return () => clearTimeout(id);
  }, [text]);
  return (
    <input
      type="search"
      value={text}
      onChange={(e) => setText(e.target.value)}
      placeholder="Search unit #, VIN, plate, make, model, owner…"
      aria-label="Search fleet"
      className={`${FORM_INPUT_CLS} max-w-xl`}
    />
  );
}
