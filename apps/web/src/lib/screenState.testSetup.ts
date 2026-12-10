import { afterEach } from "vitest";
import { clearScreenState } from "./screenState";

// Each test starts with a default view, like a fresh browser load.
afterEach(clearScreenState);
