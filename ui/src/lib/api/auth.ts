import { QueryClient, queryOptions } from "@tanstack/react-query";
import type { AuthProviderResponse } from "./types";
import type { AppState } from "../app-state";
import { client } from "./client";

export const currentUserQuery = queryOptions({
  queryKey: ["me"],
  queryFn: async () => {
    const { data } = await client.GET("/me/profile");
    return data!;
  },
  refetchInterval: false,
  throwOnError: true,
});

/** The auth providers that users with this email address may log in with */
export async function getAuthProviders(
  email: string,
): Promise<AuthProviderResponse[]> {
  const email_domain = email.split("@")[1];
  const { data } = await client.GET("/auth/providers/", {
    params: { query: { email_domain } },
  });
  return data!.data;
}

export async function logout(queryClient: QueryClient, appState: AppState) {
  appState.clear();
  queryClient.clear();
  await client.POST("/auth/logout");
}

/** Sets whether the current user's jobs are exported without naming them */
export async function setExcludedFromStatistics(isExcluded: boolean) {
  const { data } = await client.PATCH("/me/profile", {
    body: { is_excluded_from_statistics: isExcluded },
  });
  return data!;
}

/** Everything MSS holds about the current user, as the JSON they may download */
export async function getMyData(): Promise<Blob> {
  const { data } = await client.GET("/me/data");
  return new Blob([JSON.stringify(data, null, 2)], {
    type: "application/json",
  });
}

/** Erases the current user, who confirms with their own email, and clears the app */
export async function eraseMe(
  email: string,
  queryClient: QueryClient,
  appState: AppState,
) {
  await client.DELETE("/me/", { body: { email } });
  appState.clear();
  queryClient.clear();
}
