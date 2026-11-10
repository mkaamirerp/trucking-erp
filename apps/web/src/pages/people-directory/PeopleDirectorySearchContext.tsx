import { createContext, useContext, useMemo, useState, type ReactNode } from "react";

type Ctx = {
  query: string;
  setQuery: (q: string) => void;
};

const PeopleDirectorySearchContext = createContext<Ctx | null>(null);

export function PeopleDirectorySearchProvider({ children }: { children: ReactNode }) {
  const [query, setQuery] = useState("");
  const value = useMemo(() => ({ query, setQuery }), [query]);
  return (
    <PeopleDirectorySearchContext.Provider value={value}>{children}</PeopleDirectorySearchContext.Provider>
  );
}

export function usePeopleDirectorySearch() {
  const ctx = useContext(PeopleDirectorySearchContext);
  if (!ctx) throw new Error("usePeopleDirectorySearch outside provider");
  return ctx;
}
