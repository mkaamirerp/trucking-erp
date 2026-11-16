import { Route, Routes } from "react-router-dom";
import PeopleDirectoryRoutes from "./people-directory/PeopleDirectoryRoutes";

export default function PeopleWorkspacePage() {
  return (
    <Routes>
      <Route path="*" element={<PeopleDirectoryRoutes />} />
    </Routes>
  );
}
