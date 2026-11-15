import { useEffect, useId, useState } from "react";
import { listTruckAssetTypeSuggestions } from "../../api";
import { FORM_INPUT_CLS } from "./FormField";

/** Free-text asset type with autocomplete suggestions (not a dropdown): the owner can type anything. */
export default function AssetTypeInput({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  const listId = useId();
  const [options, setOptions] = useState<string[]>([]);
  useEffect(() => {
    let alive = true;
    listTruckAssetTypeSuggestions()
      .then((r) => alive && setOptions(Array.isArray(r) ? r : []))
      .catch(() => alive && setOptions([]));
    return () => {
      alive = false;
    };
  }, []);
  return (
    <>
      <input
        value={value}
        onChange={(e) => onChange(e.target.value)}
        list={listId}
        maxLength={100}
        autoComplete="off"
        className={FORM_INPUT_CLS}
        placeholder="Day Cab"
        aria-label="Asset type"
      />
      <datalist id={listId}>
        {options.map((o) => (
          <option key={o} value={o} />
        ))}
      </datalist>
    </>
  );
}
