import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { eraseMe } from "@/lib/api/auth";
import type { ErrorInfo } from "@/lib/api/client";
import { useAppStore } from "@/lib/app-state";
import { useQueryClient } from "@tanstack/react-query";
import { useCallback, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

export function DeleteAccountDialog({ email }: Props) {
  const queryClient = useQueryClient();
  const appState = useAppStore();
  const navigate = useNavigate();
  const [typedEmail, setTypedEmail] = useState("");
  const [error, setError] = useState<ErrorInfo | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);
  const isConfirmed = typedEmail.trim().toLowerCase() === email.toLowerCase();

  const handleDelete = useCallback(async () => {
    setIsDeleting(true);
    setError(null);
    try {
      await eraseMe(typedEmail.trim(), queryClient, appState);
      navigate("/login");
    } catch (exp) {
      setError(exp as ErrorInfo);
    } finally {
      setIsDeleting(false);
    }
  }, [typedEmail, queryClient, appState, navigate]);

  return (
    <Dialog onOpenChange={() => setError(null)}>
      <DialogTrigger asChild>
        <Button variant="destructive" data-cy-delete-account>
          Delete
        </Button>
      </DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Delete your account?</DialogTitle>
          <DialogDescription>
            Your account, app tokens, personal project and its jobs, requests
            and notices are erased. Jobs you ran on shared projects stay with
            those projects, without your name, circuits or results.
          </DialogDescription>
        </DialogHeader>
        <div className="grid gap-2">
          <Label htmlFor="confirm-email">
            Type your email, {email}, to confirm
          </Label>
          <Input
            id="confirm-email"
            data-cy-confirm-email
            autoComplete="off"
            value={typedEmail}
            onChange={(event) => setTypedEmail(event.target.value)}
          />
        </div>
        {error && (
          <div role="alert" className="text-sm text-destructive grid gap-1">
            <p>{error.message}</p>
            {error.status === 409 && (
              <p>
                Ask for each project to be transferred on the{" "}
                <Link to="/projects" className="underline">
                  projects page
                </Link>
                .
              </p>
            )}
          </div>
        )}
        <DialogFooter>
          <Button
            variant="destructive"
            data-cy-confirm-delete-account
            disabled={!isConfirmed || isDeleting}
            onClick={handleDelete}
          >
            Delete my account
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

interface Props {
  email: string;
}
