import { createContext, useContext, useMemo, type ReactNode } from "react";
import { useScreenState } from "../../lib/screenState";

type Ctx = {
  query: string;
  setQuery: (q: string) => void;
};

const PeopleDirectorySearchContext = createContext<Ctx | null>(null);

export function PeopleDirectorySearchProvider({ children }: { children: ReactNode }) {
  const [query, setQuery] = useScreenState("people.q", "");
  const value = useMemo(() => ({ query, setQuery }), [query, setQuery]);
  return (
    <PeopleDirectorySearchContext.Provider value={value}>{children}</PeopleDirectorySearchContext.Provider>
  );
}

export function usePeopleDirectorySearch() {
  const ctx = useContext(PeopleDirectorySearchContext);
  if (!ctx) throw new Error("usePeopleDirectorySearch outside provider");
  return ctx;
}
