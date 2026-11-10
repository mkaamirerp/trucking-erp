import { Route, Routes } from "react-router-dom";
import { PEOPLE_DIR } from "./constants";
import PeopleDirectoryList from "./PeopleDirectoryList";
import PeopleDirectoryNewHires from "./PeopleDirectoryNewHires";
import PeopleDirectoryOverview from "./PeopleDirectoryOverview";
import PeopleDirectoryPersonPage from "./PeopleDirectoryPersonPage";
import PeopleDirectoryRolesPage from "./PeopleDirectoryRolesPage";
import PeopleDirectoryShell from "./PeopleDirectoryShell";
import PeopleDirectoryStubPage from "./PeopleDirectoryStubPage";
import PeopleDirectoryTerminated from "./PeopleDirectoryTerminated";

export default function PeopleDirectoryRoutes() {
  return (
    <Routes>
      <Route element={<PeopleDirectoryShell />}>
        <Route index element={<PeopleDirectoryOverview />} />
        <Route path="directory" element={<PeopleDirectoryList />} />
        <Route path="new-hires" element={<PeopleDirectoryNewHires />} />
        <Route
          path="groups"
          element={
            <PeopleDirectoryStubPage
              title="Groups"
              body="Organizational groups (yards, teams, offices) are not stored in the database yet. This rail item matches the mockup layout only."
            />
          }
        />
        <Route path="roles" element={<PeopleDirectoryRolesPage />} />
        <Route path="terminated" element={<PeopleDirectoryTerminated />} />
        <Route
          path="audit"
          element={
            <PeopleDirectoryStubPage
              title="Audit log"
              eyebrow="Monitor"
              body="Tenant-wide People maintenance audit aggregation is not available. Open a person profile → Activity for correction history on that person."
              links={[{ href: PEOPLE_DIR.directory, label: "Open directory" }]}
            />
          }
        />
        <Route
          path="sign-ins"
          element={
            <PeopleDirectoryStubPage
              title="Sign-in log"
              eyebrow="Monitor"
              body="Tenant-wide sign-in history for People is not exposed via the People workspace API. Use platform tools or person Account & security where available."
            />
          }
        />
        <Route path=":personId" element={<PeopleDirectoryPersonPage />} />
        <Route path=":personId/:tab" element={<PeopleDirectoryPersonPage />} />
      </Route>
    </Routes>
  );
}
