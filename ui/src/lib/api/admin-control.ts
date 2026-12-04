import { keepPreviousData, queryOptions } from "@tanstack/react-query";
import type { GeneralMessage } from "./types";
import { client } from "./client";

export function getRecalibrationInfoQuery(backend: string) {
  return queryOptions({
    queryKey: ["admin", "recalibration", backend, "info"],
    queryFn: async () => {
      const { data } = await client.GET(
        "/admin/bcc/recalibration/{backend}/info",
        { params: { path: { backend } } },
      );
      return data!;
    },
    throwOnError: true,
  });
}

export async function startRecalibration(
  backend: string,
): Promise<GeneralMessage> {
  const { data } = await client.POST(
    "/admin/bcc/recalibration/{backend}/init",
    { params: { path: { backend } } },
  );
  return data!;
}

export async function stopRecalibration(
  backend: string,
): Promise<GeneralMessage> {
  const { data } = await client.POST(
    "/admin/bcc/recalibration/{backend}/cancel",
    { params: { path: { backend } } },
  );
  return data!;
}

export async function switchBackendOn(
  backend: string,
): Promise<GeneralMessage> {
  const { data } = await client.POST("/admin/bcc/switch/{backend}/on", {
    params: { path: { backend } },
  });
  return data!;
}

export async function switchBackendOff(
  backend: string,
): Promise<GeneralMessage> {
  const { data } = await client.POST("/admin/bcc/switch/{backend}/off", {
    params: { path: { backend } },
  });
  return data!;
}

/** The users whose email holds the search text, for an admin, with when each was last active */
export function getUsersQuery(search: string) {
  return queryOptions({
    queryKey: ["admin", "users", search],
    queryFn: async () => {
      const { data } = await client.GET("/admin/users/", {
        params: { query: { search: search || undefined } },
      });
      return data!;
    },
    // the last search's users stay listed while the next loads, so a row's dialog stays open
    placeholderData: keepPreviousData,
    throwOnError: true,
  });
}

/** Erases the user from MSS and its backends */
export async function eraseUser(userId: string): Promise<void> {
  await client.DELETE("/admin/users/{user_id}", {
    params: { path: { user_id: userId } },
  });
}
