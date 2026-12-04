import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";
import { Input } from "@/components/ui/input";
import { useDebouncedValue } from "@/hooks/use-debounced-value";
import { eraseUser, getUsersQuery } from "@/lib/api/admin-control";
import type { ErrorInfo } from "@/lib/api/client";
import { formatRelative } from "@/lib/time";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { DateTime } from "luxon";
import { useCallback, useState } from "react";

export function UsersCard() {
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const settledSearch = useDebouncedValue(search, 300);
  const { data: users = [] } = useQuery(getUsersQuery(settledSearch));
  const [error, setError] = useState<ErrorInfo | null>(null);

  const handleErase = useCallback(
    async (userId: string) => {
      setError(null);
      try {
        await eraseUser(userId);
        await queryClient.invalidateQueries({ queryKey: ["admin", "users"] });
      } catch (exp) {
        setError(exp as ErrorInfo);
      }
    },
    [queryClient],
  );

  return (
    <Card data-testid="users-card">
      <CardHeader>
        <CardTitle className="text-base">Users</CardTitle>
        <CardDescription>
          When each was last active, and erasing one with all this service holds
          about them.
        </CardDescription>
      </CardHeader>
      <CardContent className="grid gap-3">
        <Input
          aria-label="Search users by email"
          placeholder="Search by email"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
        {error && (
          <p role="alert" className="text-sm text-destructive">
            {error.message}
          </p>
        )}
        <ul className="grid gap-2">
          {users.map((user) => (
            <li key={user.id} className="flex items-center gap-3 text-sm">
              <span className="mr-auto truncate">{user.email}</span>
              <span className="text-muted-foreground">
                {user.last_active_at
                  ? `active ${formatRelative(DateTime.fromISO(user.last_active_at))}`
                  : "never active"}
              </span>
              <ConfirmDialog
                trigger={
                  <Button
                    size="sm"
                    variant="outline"
                    className="text-destructive border-destructive"
                    data-cy-erase-user={user.email}
                  >
                    Erase
                  </Button>
                }
                title={`Erase ${user.email}?`}
                description="Their account, app tokens, personal project and its jobs, requests and notices are erased here and on every backend. It cannot be undone."
                confirmBtnLabel="Erase"
                onConfirm={() => handleErase(user.id)}
              />
            </li>
          ))}
        </ul>
      </CardContent>
    </Card>
  );
}
