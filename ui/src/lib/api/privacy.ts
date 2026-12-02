import { queryOptions } from "@tanstack/react-query";
import { client } from "./client";

/** Who answers for the data this service holds, how long it keeps it, and whether it exports it */
export const privacySummaryQuery = queryOptions({
  queryKey: ["privacy"],
  queryFn: async () => {
    const { data } = await client.GET("/privacy");
    return data!;
  },
  refetchInterval: false,
  throwOnError: true,
});
